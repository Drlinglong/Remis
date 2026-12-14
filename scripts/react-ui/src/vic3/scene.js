import { bindGui } from './bindings/index.js';
import { previewBranches } from './bindings/bindGui.js';
import { previewState } from './bindings/previewState.js';
import { prepareRanking } from './bindings/ranking.js';
import { characterContextKey } from './bindings/characterSlots.js';
import { portraitCamera, silhouette } from './textures/samplePortrait.js';
import { loadFonts } from './fonts/index.js';
import { createTextureStore } from './textures/index.js';
import { makeReader } from './reading/samples.js';
import { includeSampleFlags } from './reading/sampleCountries.js';
import { layoutGui } from './render/layout.js';
import { attachTextIcons } from './render/textIcons.js';

const sampleTextures = new Map([
  ['[InterestGroup.GetTexture]', 'gfx/interface/icons/ig_icons/intelligensia.dds'],
  ['[Company.GetCompanyType.GetIcon]', 'gfx/interface/icons/company_icons/historical_company_icons/gb_eic.dds'],
]);

function displayAssets(root, { illustrative, still }) {
  const media = [];
  let portrait = 0;
  function walk(node, inSlot = false) {
    const slot = inSlot || !!characterContextKey(node.props.datacontext);
    if (illustrative && node.placeholder === 'dynamic' && sampleTextures.has(node.props.texture)) {
      const source = node.props.texture;
      node.props.texture = sampleTextures.get(source);
      media.push({ kind: 'icon', source, path: node.props.texture });
    }
    // This tree comes from bindGui, never from the editable source or the compiler cache.
    if (node.placeholder === 'video' && (illustrative || still)) {
      node.props.texture = still || 'gfx/loadingscreens/victoria3_load_0.dds';
      media.push({ kind: 'video', source: node.props.video, path: node.props.texture });
    }
    if (node.placeholder === 'portrait' && illustrative) {
      portrait++;
      node.props.texture = 'gfx/portraits/placeholder/placeholder_portrait' + ((portrait - 1) % 12 + 1) + '.dds';
      const source = node.props.portrait_texture ? node : node.children.find(c => c.props.portrait_texture);
      const mask = node.props.mask || source?.props.mask;
      node.sampleCamera = portraitCamera(source?.props.portrait_texture, slot);
      if (typeof mask === 'string' && !mask.startsWith('[')) node.children.push({
        kind: 'modify_texture', type: 'modify_texture', file: node.file, line: node.line,
        props: { texture: mask, blend_mode: 'alphamultiply' }, children: [],
      });
      media.push({ kind: 'portrait', path: node.props.texture, camera: node.sampleCamera });
    }
    for (const child of node.children) walk(child, slot);
  }
  walk(root);
  return media;
}

export async function loadScene({ catalog, entry, event, strings, language, illustrative, image, overrides, flags }) {
  const localFlags = new Map(flags);
  const state = previewState(localFlags);
  const probeLists = /GetGlobalList\s*\(/i.test(catalog.definitions?.get(entry.file));
  const expanded = catalog.expand(entry.id, { descend: previewBranches(state, probeLists) });
  if (!expanded.root) throw new Error(expanded.diagnostics[0]?.message || 'No renderable GUI root.');
  const ranking = probeLists ? prepareRanking(expanded.root, state, localFlags, strings) : null;
  const bound = bindGui(expanded.root, { event, strings, overrides, state, buildingIcons: catalog.buildingIcons });
  if (!bound.root) throw new Error('This root is hidden by its visibility rule.');
  const still = image ? 'gfx/remis-preview.' + image.name.split('.').at(-1).toLowerCase() : '';
  const media = displayAssets(bound.root, { illustrative, still });
  const readFile = path => still && path === still ? image : catalog.readFile(path);
  const textures = createTextureStore(readFile);
  const fonts = await loadFonts(readFile, language, bound.root);
  const dispose = () => { textures.dispose(); fonts.dispose(); };
  try {
    const textIcons = includeSampleFlags(catalog.textIcons, strings);
    const reader = makeReader({ language, strings, customKeys: catalog.customKeys, numbers: state.numbers, flagIcons: true });
    const extraTexts = [];
    function collect(node) {
      if (node.text) extraTexts.push(reader.text(node.text));
      node.children.forEach(collect);
    }
    collect(bound.root);
    const icons = attachTextIcons(bound.root, textIcons, { extraTexts });
    const extra = media.some(m => m.camera) ? [{ props: { texture: silhouette } }] : [];
    const assets = await textures.load([bound.root, ...extra, ...icons]);
    const diagnostics = [
      ...expanded.diagnostics, ...assets,
      ...bound.diagnostics.filter(item => !catalog.demo || item.code !== 'runtime-expression'),
      ...(catalog.demo ? [] : fonts.diagnostics), ...catalog.diagnostics,
    ];
    return { ...bound, language, strings, customKeys: catalog.customKeys, textIcons, ranking,
      fonts, textures, media, diagnostics, dispose, choices: state.choices, defaults: state.defaults, numbers: state.numbers };
  } catch (err) {
    dispose();
    throw err;
  }
}

function asSample(node, context, parentSlot) {
  const { reader, enabled, labels, example, slots } = context;
  const slot = slots.get(characterContextKey(node.props.datacontext)) ?? parentSlot;
  const displayNode = example && node.props.text === 'DELEGATION_VISIT' ? { ...node, text: example } : node;
  const sample = { ...displayNode };
  if (sample.text) {
    const brokenEnd = /^#[\w_+;-]+[ \t]+[^#]+#$/.test(sample.text);
    const parts = reader.parts(brokenEnd ? sample.text + '!' : sample.text, slot);
    if (enabled) sample.text = parts.map(p => p.text).join('');
    if (!node.sampleDecoration) labels.push({ node: sample, parts, brokenEnd });
  }
  sample.children = node.children.filter(child => enabled || !child.sampleRow)
    .map(child => asSample(child, context, slot));
  return sample;
}

export function measureScene(loaded, { enabled, values, viewport, context, example }) {
  const reader = makeReader({ language: loaded.language, values, strings: loaded.strings,
    customKeys: loaded.customKeys, numbers: loaded.numbers, flagIcons: true });
  const labels = [];
  const slots = new Map();
  for (const [name, value] of loaded.defaults || []) {
    if (value === 'set') slots.set(name, { name, index: 0 });
  }
  for (const [name, value] of loaded.defaults || []) {
    if (value === 'unset') slots.set(name, { name, index: slots.size });
  }
  const root = asSample(loaded.root, { reader, enabled, labels, example, slots });
  const { fonts, textures } = loaded;
  attachTextIcons(root, loaded.textIcons, { textures });
  const layout = layoutGui(root, { context, textures, fonts, viewport });
  for (const { node, brokenEnd } of labels) {
    if (brokenEnd) layout.diagnostics.push({ code: 'format-end', file: node.file, line: node.line,
      message: 'Possible missing ! in the closing #! of ' + (node.props.text || node.type) });
  }
  const ranking = loaded.ranking && { ...loaded.ranking,
    labels: [...loaded.ranking.labels].map(([value, name]) => [value, reader.text(name)]) };
  return {
    ...layout, labels, textures, ranking, media: loaded.media, choices: loaded.choices, defaults: loaded.defaults,
    diagnostics: [...layout.diagnostics, ...loaded.diagnostics],
    variables: [...reader.variables.values()],
  };
}
