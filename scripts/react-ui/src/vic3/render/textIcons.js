import { clamp, number, pair } from './geometry.js';

export const MAX_PREVIEW_TEXT = 16_000;
export const TEXT_ICON = /@([\w.-]+)!/g;

const MAX_ICON_DEFINITIONS = 2_048;
const MAX_PRELOAD_TEXTURES = 512;

export function createTextIconIndex(gui) {
  const index = new Map();
  const definitions = gui.roots.filter(entry => entry.kind === 'texticon' && !entry.isType);
  for (const entry of definitions.slice(-MAX_ICON_DEFINITIONS)) {
    const { root } = gui.expand(entry.id);
    const name = root?.props.icon;
    if (typeof name !== 'string' || !/^[\w.-]+$/.test(name)) continue;
    for (const node of root.children) {
      if (node.kind !== 'iconsize' || typeof node.props.texture !== 'string' || !node.props.texture) continue;
      const key = name.toLowerCase();
      const fontsize = Math.max(1, number(node.props.fontsize, 17));
      if (!index.has(key)) index.set(key, new Map());
      // The same icon can have separate artwork at different font sizes.
      // An effective source loaded later replaces a definition at the same size.
      index.get(key).set(fontsize, node);
    }
  }
  return index;
}

function iconVariants(definitions, textures) {
  const icons = [];
  for (const [fontsize, node] of definitions) {
    const natural = textures?.size(node);
    if (textures && !natural) continue;
    const [width, height] = pair(node.props.size);
    const [x, y] = pair(node.props.offset);
    const scale = value => clamp(value / fontsize, 0.125, 4);
    icons.push({ node, fontsize,
      width: scale(number(width, natural?.width ?? fontsize)),
      height: scale(number(height, natural?.height ?? fontsize)),
      x: clamp(number(x) / fontsize, -2, 2),
      y: y === undefined ? null : clamp(number(y) / fontsize, -2, 2),
    });
  }
  return icons;
}

export function attachTextIcons(root, index, { extraTexts = [], textures } = {}) {
  if (!index?.size) return [];
  const preload = new Map();
  const resolved = new Map();
  function resolve(name, definitions) {
    if (resolved.has(name)) return resolved.get(name);
    const variants = iconVariants(definitions, textures);
    resolved.set(name, variants);
    for (const { node } of variants) {
      const { texture } = node.props;
      if (preload.size < MAX_PRELOAD_TEXTURES && !preload.has(texture)) preload.set(texture, node);
    }
    return variants;
  }

  function find(text) {
    if (typeof text !== 'string' || !text.includes('@')) return;
    const used = new Map();
    for (const [, raw] of text.slice(0, MAX_PREVIEW_TEXT).matchAll(TEXT_ICON)) {
      const name = raw.toLowerCase();
      const definitions = index.get(name);
      if (!definitions || used.has(name)) continue;
      const variants = resolve(name, definitions);
      if (variants.length) used.set(name, variants);
    }
    return used.size ? used : undefined;
  }

  const nodes = root ? [root] : [];
  while (nodes.length) {
    const node = nodes.pop();
    const icons = find(node.text);
    if (icons) node.textIcons = icons;
    else if (node.textIcons) delete node.textIcons;
    for (let i = (node.children?.length ?? 0) - 1; i >= 0; i -= 1) nodes.push(node.children[i]);
  }
  for (const text of extraTexts) find(text);
  return [...preload.values()];
}

export function inlineIcon(variants, size) {
  if (!variants) return null;
  const icon = variants.reduce((nearest, variant) =>
    Math.abs(variant.fontsize - size) < Math.abs(nearest.fontsize - size) ? variant : nearest);
  const height = size * icon.height;
  // Approximate a baseline-relative offset when Canvas paints text from its middle baseline.
  const y = icon.y === null ? -height / 2 : size * (0.35 + icon.y) - height;
  return { node: icon.node, width: size * icon.width, height, x: size * icon.x, y };
}
