import assert from 'node:assert/strict';
import { lstat, open, opendir, realpath } from 'node:fs/promises';
import { isAbsolute, join, relative, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { chromium } from 'playwright';
import {
  isPreviewFile, normalizePreviewPath, parseRelativePath, PREVIEW_ROOTS,
} from '../src/vic3/files/paths.js';

export const OUTPUT = fileURLToPath(new URL('../../../build/vic3-preview/', import.meta.url));
export const HTML = join(OUTPUT, 'Remis-Vic3.html');
export const PAGE_URL = pathToFileURL(HTML).href;
export const TIMEOUT = 90_000;
const MAX_FILE_BYTES = 64 * 1024 * 1024;
const MAX_DIRECTORY_ENTRIES = 25_000;
export const NETWORK_URL = /^(?:https?|ftp|wss?):/i;
const NETWORK_PATH = /^[\\/]{2}/;

export async function fixtureRoot(variable) {
  const input = process.env[variable];
  assert(input && isAbsolute(input) && !NETWORK_PATH.test(input), `${variable} must be an absolute local directory.`);
  const root = await realpath(input).catch(() => null);
  assert(root && !NETWORK_PATH.test(root) && (await lstat(root)).isDirectory(), `${variable} does not point to a local directory.`);
  return root;
}

async function statOrMissing(path) {
  try {
    return await lstat(path);
  } catch (error) {
    if (error.code === 'ENOENT' || error.code === 'ENOTDIR') return null;
    throw error;
  }
}

async function fixtureEntry(root, parts) {
  let path = root;
  let info = await statOrMissing(path);
  for (const part of parts) {
    if (!info?.isDirectory() || info.isSymbolicLink()) return null;
    path = join(path, part);
    info = await statOrMissing(path);
  }
  if (!info || info.isSymbolicLink()) return null;
  const canonical = await realpath(path);
  const rel = relative(root, canonical);
  if (NETWORK_PATH.test(canonical) || isAbsolute(rel) || rel === '..' || rel.startsWith(`..${sep}`)) return null;
  return { path: canonical, info };
}

async function listFixtureDirectory({ path }, parts) {
  const entries = [];
  let count = 0;
  for await (const entry of await opendir(path)) {
    if (++count > MAX_DIRECTORY_ENTRIES) throw new Error('Fixture directory exceeded the smoke test entry limit.');
    const relativePath = parseRelativePath(entry.name);
    if (relativePath?.length !== 1 || entry.isSymbolicLink()) continue;
    if (parts[0] === 'common' && parts.length === 1 && !normalizePreviewPath('common/' + entry.name)) continue;
    if (entry.isDirectory() && (parts.length || PREVIEW_ROOTS.includes(entry.name.toLowerCase()))) {
      entries.push({ name: entry.name, kind: 'directory' });
    } else if (entry.isFile() && isPreviewFile([...parts, entry.name])) {
      entries.push({ name: entry.name, kind: 'file' });
    }
  }
  return entries;
}

async function readFixtureFile({ path, info }) {
  if (info.size > MAX_FILE_BYTES) throw new Error('Fixture file exceeded the smoke test byte limit.');
  const file = await open(path, 'r');
  try {
    const bytes = Buffer.allocUnsafe(info.size);
    let offset = 0;
    while (offset < bytes.length) {
      const { bytesRead } = await file.read(bytes, offset, bytes.length - offset, offset);
      if (!bytesRead) break;
      offset += bytesRead;
    }
    return bytes.subarray(0, offset).toString('base64');
  } finally {
    await file.close();
  }
}

async function provideFixtureRequest(root, operation, path) {
  if (!root || !['directory', 'file', 'entries', 'read'].includes(operation)) return null;
  const atRoot = operation === 'entries' && path === '';
  const commonFolder = path === 'common' && (operation === 'entries' || operation === 'directory');
  const normalized = atRoot ? [] : commonFolder ? ['common'] : normalizePreviewPath(path);
  if (!normalized) return null;
  const fileRequest = operation === 'file' || operation === 'read';
  if (fileRequest && !isPreviewFile(normalized)) return null;
  const parts = atRoot ? [] : parseRelativePath(path);
  const entry = await fixtureEntry(root, parts);
  if (!entry || (fileRequest ? !entry.info.isFile() : !entry.info.isDirectory())) return null;
  if (operation === 'entries') return listFixtureDirectory(entry, normalized);
  if (operation === 'read') return readFixtureFile(entry);
  return true;
}

export async function installLocalPicker(page, fixtures, label = 'AADG') {
  await page.exposeFunction('__remisReadFixture', async (source, operation, path) => {
    if (page.url() !== PAGE_URL) throw new Error('Fixture data is only available to the local preview page.');
    try {
      return await provideFixtureRequest(fixtures.get(source), operation, path);
    } catch {
      throw new Error(`Unable to ${operation === 'entries' ? 'list' : 'read'} a local preview fixture.`);
    }
  });
  await page.addInitScript(modName => {
    const sources = ['game', 'mod', 'translation'];
    const labels = { game: 'game', mod: modName, translation: 'Translation' };
    const missing = () => new DOMException('Fixture entry is unavailable.', 'NotFoundError');
    const withName = (path, name) => path ? `${path}/${name}` : name;

    function localFileHandle(source, path, name) {
      return {
        name,
        kind: 'file',
        async getFile() {
          const data = await globalThis.__remisReadFixture(source, 'read', path);
          if (data === null) throw missing();
          const bytes = Uint8Array.fromBase64 ? Uint8Array.fromBase64(data) : Uint8Array.from(atob(data), value => value.charCodeAt(0));
          return new File([bytes], name);
        },
      };
    }

    function localDirectoryHandle(source, path, name) {
      return {
        name,
        kind: 'directory',
        async getDirectoryHandle(childName) {
          const target = withName(path, childName);
          if (!await globalThis.__remisReadFixture(source, 'directory', target)) throw missing();
          return localDirectoryHandle(source, target, childName);
        },
        async getFileHandle(childName) {
          const target = withName(path, childName);
          if (!await globalThis.__remisReadFixture(source, 'file', target)) throw missing();
          return localFileHandle(source, target, childName);
        },
        async *entries() {
          const entries = await globalThis.__remisReadFixture(source, 'entries', path);
          if (!entries) throw missing();
          for (const child of entries) {
            const target = withName(path, child.name);
            const handle = child.kind === 'directory' ? localDirectoryHandle : localFileHandle;
            yield [child.name, handle(source, target, child.name)];
          }
        },
      };
    }

    Object.defineProperty(globalThis, 'showDirectoryPicker', {
      configurable: true,
      value: async () => {
        const source = sources.shift();
        if (!source) throw new DOMException('No fixture selection remains.', 'AbortError');
        return localDirectoryHandle(source, '', labels[source]);
      },
    });
  }, label);
}

export async function launchBrowser() {
  const options = { headless: true, args: ['--disable-background-networking', '--disable-component-update'] };
  const explicit = process.env.VIC3_CHROMIUM_EXECUTABLE;
  if (explicit) {
    assert(isAbsolute(explicit) && !NETWORK_PATH.test(explicit), 'VIC3_CHROMIUM_EXECUTABLE must be an absolute local path.');
    return chromium.launch({ ...options, executablePath: explicit });
  }
  try {
    return await chromium.launch(options);
  } catch (error) {
    if (!String(error.message).includes("Executable doesn't exist")) throw error;
  }
  for (const channel of ['chrome', 'msedge']) {
    try {
      return await chromium.launch({ ...options, channel });
    } catch (error) {
      if (!String(error.message).includes('is not found')) throw error;
    }
  }
  throw new Error('No local Playwright Chromium, Google Chrome, or Microsoft Edge executable is available.');
}

export async function selectWindow(page, name) {
  const select = page.locator('select[data-testid="gui-root"]');
  const value = await select.locator('option').evaluateAll((entries, requested) => entries.find(entry =>
    entry.textContent.split('—')[0].replace(/^type\s*·\s*/, '').trim() === requested)?.value, name);
  assert(value, `Missing selectable GUI window ${name}.`);
  await select.selectOption(value, { timeout: TIMEOUT });
}
