import { compileGui, parseParadoxScript } from './compiler/index.js';
import { readEvents, readLocalization } from './bindings/index.js';
import { LanguageMapping } from '../utils/paradoxMapping.js';
import { createTextIconIndex } from './render/textIcons.js';

const MAX_FILES = 4096;
const MAX_SOURCE = 8 * 1024 * 1024;
const MAX_GROUP = 52 * 1024 * 1024;
const languages = new Set(Object.values(LanguageMapping));

function localeOf(path) {
  const folder = path.toLowerCase().split('/').find(part => languages.has(part));
  return folder || path.match(/_l_([a-z_]+)\.yml$/i)?.[1]?.toLowerCase() || '';
}

async function listFiles(sources, prefix, suffix, requiredSource) {
  const files = new Map();
  for (const [order, source] of sources.entries()) {
    const paths = await source.list(prefix, suffix);
    if (source === requiredSource && !paths.length) {
      throw new Error('No translation files · Select a pack containing localization/**/*.yml');
    }
    for (const path of paths.sort()) files.set(path.toLowerCase(), { path, order, source });
  }
  return Array.from(files.values()).sort((a, b) => a.order - b.order || a.path.localeCompare(b.path, 'en'));
}

async function readScripts(entries, signal) {
  if (entries.length > MAX_FILES) throw new Error('Too many scripts in one input group (4096 maximum).');
  let bytes = 0;
  const scripts = [];
  for (let i = 0; i < entries.length; i += 12) {
    signal?.throwIfAborted();
    const batch = await Promise.all(entries.slice(i, i + 12).map(async ({ path, source }) => {
      const file = await source.readFile(path);
      if (!file) throw new Error('Missing file · ' + path);
      bytes += file.size;
      if (file.size > MAX_SOURCE || bytes > MAX_GROUP) throw new Error('Script size limit · ' + path);
      const text = new TextDecoder('utf-8').decode(await file.arrayBuffer());
      return { path, text };
    }));
    scripts.push(...batch);
  }
  signal?.throwIfAborted();
  return scripts;
}

export function selectRoot(catalog, previous) {
  const { roots, events } = catalog;
  const instances = roots.filter(r => !r.isType);
  const modWindows = new Set(events.filter(e => e.overlay).map(e => e.window));
  const custom = instances.filter(r => r.overlay && modWindows.has(r.name));
  return roots.find(r => r.id === previous) ?? custom.find(r => r.name !== 'event_window') ?? custom[0]
    ?? instances.find(r => r.overlay) ?? instances.find(r => r.name === 'event_window_2char')
    ?? instances.find(r => r.name === 'event_window') ?? instances[0] ?? roots[0];
}

// For a pair of complementary labels, choose the label for an unset variable
// as a preview. Do not extrapolate this to arbitrary game triggers.
function variableTest(trigger) {
  let node = trigger;
  function only(key) {
    const entries = node?.value?.entries;
    return entries?.length === 1 && entries[0].key?.toLowerCase() === key ? entries[0] : null;
  }
  node = only('root') ?? node;
  const inverse = only('not');
  node = inverse ?? node;
  const variable = only('has_variable')?.value;
  return variable?.kind === 'scalar' ? { name: variable.value, inverse: !!inverse } : null;
}

function customLocalization(files) {
  const customKeys = new Map();
  for (const file of files) {
    const parsed = parseParadoxScript(file);
    for (const entry of parsed.entries) {
      if (entry.kind !== 'assignment' || entry.value.kind !== 'block') continue;
      const candidates = [];
      const conditional = [];
      for (const child of entry.value.entries) {
        if (child.key !== 'text' || child.value.kind !== 'block') continue;
        const items = child.value.entries;
        const key = items.find(i => i.key === 'localization_key')?.value;
        if (key?.kind !== 'scalar') continue;
        const trigger = items.find(i => i.key === 'trigger');
        if (!trigger) candidates.push(key.value);
        else conditional.push({ key: key.value, test: variableTest(trigger) });
      }
      if (!candidates.length && conditional.length === 2) {
        const [a, b] = conditional;
        if (a.test && b.test && a.test.name === b.test.name && a.test.inverse !== b.test.inverse) {
          candidates.push(a.test.inverse ? a.key : b.key);
        }
      }
      customKeys.set(entry.key, candidates);
    }
  }
  return customKeys;
}

async function readBuildingIcons(sources, signal) {
  const entries = await listFiles(sources, 'common/buildings', '.txt');
  const icons = new Map();
  for (const file of await readScripts(entries, signal)) {
    for (const entry of parseParadoxScript(file).entries) {
      if (entry.kind !== 'assignment' || entry.value.kind !== 'block') continue;
      const icon = entry.value.entries.find(item => item.key === 'icon')?.value;
      if (icon?.kind === 'scalar' && /^gfx\/[\w./-]+\.dds$/i.test(icon.value)) icons.set(entry.key, icon.value);
    }
  }
  return icons;
}

function localizations(locales, game) {
  const available = [...new Set(locales.map(e => localeOf(e.path)).filter(Boolean))];
  const modLocales = [...new Set(locales.filter(e => e.source !== game).map(e => localeOf(e.path)).filter(Boolean))];
  return {
    available, modLocales,
    async localization(language, abort) {
      const files = locales.filter(({ path }) => !localeOf(path) || localeOf(path) === language);
      return readLocalization(await readScripts(files, abort));
    },
  };
}

export async function openCatalog(input, signal) {
  const sources = [input.game, input.mod, input.files].filter(Boolean);
  const textSources = [input.game, input.mod, input.translation, input.files].filter(Boolean);
  const [guiEntries, eventEntries, locales, custom] = await Promise.all([
    listFiles(sources, 'gui', '.gui'), listFiles(sources, 'events', '.txt'),
    listFiles(textSources, 'localization', '.yml', input.translation),
    listFiles(sources, 'common/customizable_localization', '.txt'),
  ]);
  const texts = localizations(locales, input.game);
  if (!guiEntries.length && !eventEntries.length && locales.length && !input.game && !input.mod) {
    return { input, ...texts, textOnly: true, events: [], roots: [] };
  }
  if (!guiEntries.length) throw new Error('No .gui files · Victoria 3/game/gui');
  const guiFiles = await readScripts(guiEntries, signal);
  const gui = compileGui(guiFiles);
  const definitions = new Map(guiFiles.map(({ path, text }) => [path, text]));
  const eventData = readEvents(await readScripts(eventEntries, signal));
  const customKeys = customLocalization(await readScripts(custom, signal));
  const buildingIcons = guiFiles.some(file => file.text.includes('BuildingType.GetIcon'))
    ? await readBuildingIcons(sources, signal) : new Map();
  const overlay = new Set([...guiEntries, ...eventEntries].filter(e => e.source !== input.game).map(e => e.path));
  const tag = item => ({ ...item, overlay: overlay.has(item.file) });
  const roots = gui.roots.map(tag).sort((a, b) =>
    Number(b.overlay) - Number(a.overlay) || Number(!!a.isType) - Number(!!b.isType));
  const events = eventData.events.map(tag).sort((a, b) => Number(b.overlay) - Number(a.overlay));
  const diagnostics = [...gui.diagnostics, ...eventData.diagnostics.slice(0, 100)];
  if (!roots.length) throw new Error(diagnostics[0]?.message ?? 'No window, widget or type declaration in the selected GUI files.');
  return {
    input, roots, events, definitions, ...texts, diagnostics, customKeys, buildingIcons,
    textIcons: createTextIconIndex(gui), expand: gui.expand,
    async readFile(path) {
      for (let i = sources.length - 1; i >= 0; i--) {
        const file = await sources[i].readFile(path);
        if (file) return file;
      }
      return null;
    },
  };
}
