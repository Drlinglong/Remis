import { sampleCountries, sampleFlagToken } from '../reading/sampleCountries.js';

const globalList = /^\[GetGlobalList\(\s*Concatenate\(\s*'[\w.-]+'\s*,\s*GetVariableSystem\.Get\(\s*'([\w.-]+)'\s*\)\s*\)\s*\)\]$/i;
const rowText = /^\[Localize\(\s*Concatenate\(\s*'([\w.-]+)'\s*,\s*GetVariableSystem\.Get\(\s*'([\w.-]+)'\s*\)\s*\)\s*\)\]\s*$/i;
const header = /^\[JoinText\('([ -]*)',\s*Localize\(Concatenate\('([\w.-]+)',\s*GetVariableSystem\.Get\('([\w.-]+)'\)\)\),\s*Localize\('([\w.-]+)'\)\)\]$/i;
const measurement = /\[Country\.MakeScope\.Var\('[\w.-]+'\)\.GetValue(?:\|([\w%+=-]+))?\]/i;

export function rankingVariable(model) {
  return typeof model === 'string' && model.match(globalList)?.[1];
}

function* walk(node) {
  yield node;
  for (const child of node.children) yield* walk(child);
}

// Match the structure of a ranked country list, not the name or location
// of a particular mod. Other data models still require game state.
function findTemplate(grid, key) {
  const item = grid.children.find(child => child.kind === 'item');
  if (!item) return null;
  const row = [...walk(item)];
  if (row.length > 64 || !row.some(n => n.props.datacontext === '[Scope.GetCountry]')) return null;
  const bar = row.find(n => n.kind === 'textbox' && n.props.min_width === n.props.max_width
    && String(n.props.min_width).includes("GetVariableSystem.Get('" + key + "')") && rowText.test(n.props.raw_text));
  const label = bar?.props.raw_text.match(rowText);
  if (!bar || label[2] !== key || !row.some(n => n.props.raw_text === '[Country.GetFlagTextIcon]')) return null;
  return { item, bar, prefix: label[1] };
}

// Reproducible examples sorted by size. The displayed number and bar length
// come from the same value, including the compact and percentage formats.
function rowData(id, format) {
  const seed = Array.from(id).reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) % 997, 0);
  const scale = format.includes('%') ? 96 : format.includes('D') ? 182000000 : 370;
  const top = Math.round(scale * (1 - (seed % 13) / 60));
  return sampleCountries.map((_, rank) => {
    const index = (rank * 7 + seed) % sampleCountries.length;
    const [tag, color] = sampleCountries[index];
    const share = 0.15 + 0.85 * Math.pow(1 - rank / sampleCountries.length, 1.55 + seed % 11 / 10);
    const value = Math.round(top * share);
    let label = String(value);
    if (format.includes('%')) label = (value / 10).toFixed(1) + '%';
    if (format.includes('D')) label = (value / 1000000).toFixed(1) + 'M';
    const tint = color.slice(1).match(/../g).map(hex => String(Math.min(1, parseInt(hex, 16) / 175)));
    return { tag, tint, index, label, value, ratio: value / top };
  });
}

function makeRow(template, row, pattern, strings) {
  const { item, bar } = template;
  function copy(node) {
    const props = { ...node.props };
    const clone = { ...node, props, children: node.children.map(copy) };
    if (node === bar) {
      clone.sampleLabel = strings.get(row.tag) || row.tag;
      const width = String(Math.max(50, Math.round(950 * row.ratio)));
      props.min_width = props.max_width = width;
      props.raw_text = pattern.replace(measurement, row.label) + '  ';
    }
    if (props.raw_text === '[Country.GetFlagTextIcon]') {
      clone.sampleDecoration = true;
      props.raw_text = sampleFlagToken(row.index);
      props.tooltip = strings.get(row.tag) || row.tag;
    }
    if (props.color === '[Country.GetMapColor]') props.color = row.tint;
    // This zero-sized anchor positions the bar over the flag's row. Its
    // dynamic width must not displace the flag into the next column.
    if (node.kind === 'widget' && !props.size && node.children.includes(bar)) props.size = ['0', '0'];
    return clone;
  }
  return { ...copy(item), sampleRow: row };
}

function metricLabels(nodes, key, choices, strings) {
  const labels = new Map();
  for (const node of nodes) {
    if (node.kind !== 'button' || !node.props.text) continue;
    for (const child of node.children) {
      const match = String(child.props.visible).match(/^\[GetVariableSystem\.HasValue\('([\w.-]+)',\s*'([\w.-]+)'\)\]$/);
      if (match?.[1] === key && choices.has(match[2])) labels.set(match[2], strings.get(node.props.text) || node.props.text);
    }
  }
  return labels;
}

export function prepareRanking(root, state, flags, strings) {
  const nodes = [...walk(root)];
  const grid = nodes.find(n => n.kind === 'dynamicgridbox' && rankingVariable(n.props.datamodel));
  if (!grid) return null;
  const key = rankingVariable(grid.props.datamodel);
  const choices = state.choices.get(key);
  if (!choices?.size) return null;
  const template = findTemplate(grid, key);
  if (!template) return null;
  const labels = metricLabels(nodes, key, choices, strings);
  const first = choices.values().next().value;
  const current = choices.has(flags.get(key)) ? flags.get(key) : first;
  const pattern = strings.get(template.prefix + current);
  const value = pattern?.match(measurement);
  if (!value || pattern.length > 512) return null;
  flags.set(key, current);
  state.defaults.set(key, first);
  for (const node of nodes) {
    const title = node.props.text?.match?.(header);
    if (title?.[3] !== key) continue;
    node.sampleLabel = title[4];
    node.props.text = "[Localize('" + title[2] + current + "')]" + title[1] + "[Localize('" + title[4] + "')]";
  }
  const rows = rowData(current, value[1] || '');
  grid.children = rows.map(row => makeRow(template, row, pattern, strings));
  grid.sampleList = true;
  return { key, current, labels, rows };
}
