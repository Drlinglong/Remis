import {
  allocate, axisSettings, clamp, extentOf, fillsSlot, flowAxis, gridSpec, insets, length, lower,
  number, offset, pair, splitRows, yes,
} from './geometry.js';
import { prepareText } from './text.js';

const metadata = new Set(['modify_texture', 'state', 'animation', 'tooltip', 'tooltipwidget']);
const grids = new Set(['gridbox', 'fixedgridbox', 'dynamicgridbox']);
const boxes = new Set(['hbox', 'vbox']);
const scrolls = new Set(['scrollarea', 'scrollbox']);
const dimensions = ['w', 'h'];
const total = (values, gap) => values.reduce((t, value) => t + value, 0) + gap * Math.max(0, values.length - 1);
const largest = values => Math.max(0, ...values);

function describe(node, environment) {
  const { props, kind } = node;
  const inset = insets(props);
  const box = {
    node, inset, pad: [inset.left + inset.right, inset.top + inset.bottom],
    axis: flowAxis(node), layoutBox: boxes.has(kind), scroll: scrolls.has(kind),
    clip: scrolls.has(kind) || yes(props.scissor) || yes(props.clipchildren),
    spec: kind === 'line' ? [axisSettings({}, 0), axisSettings({}, 1)]
      : [axisSettings(props, 0), axisSettings(props, 1)],
    spacing: number(props.spacing), count: number(props.wrap_count),
    texture: kind === 'line' ? null : environment.textures?.size(node), measured: null,
    children: [], backgrounds: [], dividers: [], bars: [], x: 0, y: 0, w: 0, h: 0,
  };
  for (const child of node.children) {
    if (metadata.has(child.kind) || lower(child.props.visible) === 'no') continue;
    if (child.kind.startsWith('scrollbar_')) { box.bars.push(child); continue; }
    const childBox = describe(child, environment);
    // A full-length divider with zero thickness overlays the flow. Reserving
    // its percentage length here would push all content out of its parent.
    if (child.kind === 'background') box.backgrounds.push(childBox);
    else if (kind === 'flowcontainer' && childBox.spec[box.axis].size === '100%'
      && childBox.spec[1 - box.axis].size === '0' && childBox.children.length) {
      box.dividers.push(childBox);
    } else box.children.push(childBox);
  }
  // An unsized container can pass the cross-axis budget to its expanding children.
  if (kind === 'container') {
    box.childFill = box.spec.map(({ policy, size, preferred }, axis) => !policy && size == null && preferred == null
      && box.children.some(child => !child.spec[axis].percent && number(child.spec[axis].size) <= 0 && fillsSlot(child, axis)));
  }
  return box;
}

function measureLabel(box, env, width) {
  if (!box.node.text) return null;
  const available = Math.max(1, width - box.pad[0]);
  if (box.measured === available) return box.text;
  box.measured = available;
  const name = box.node.props.font || 'EBGaramond';
  return prepareText(env.context, box.node, env.fonts?.family(name) ?? 'serif', available);
}

function flowSize(child, axis) {
  if (!child.spec[axis].percent || (child.text && yes(child.node.props.autoresize))) return child.natural[axis];
  return 0;
}

function flowBounds(box) {
  const { axis, children, spacing, count } = box;
  const spec = box.spec[axis];
  const measured = box[dimensions[axis]] || number(spec.size, spec.max);
  const limit = measured > 0 ? clamp(measured, spec.min, spec.max) : spec.max;
  const wrap = box.node.kind === 'flowcontainer' && (yes(box.node.props.wrap) || count > 0);
  const rows = splitRows(children, axis, Math.max(0, limit - box.pad[axis]), spacing, count, wrap);
  const bounds = [0, 0];
  bounds[axis] = largest(rows.map(row => total(row.map(c => flowSize(c, axis)), spacing)));
  bounds[1 - axis] = total(rows.map(row =>
    largest(row.map(c => flowSize(c, 1 - axis)))), spacing);
  return bounds;
}

function childBounds(box) {
  if (grids.has(box.node.kind)) {
    box.grid = gridSpec(box.node, box.children);
    const { columns, rows, cell, gap } = box.grid;
    return [columns, rows].map((n, i) => n * cell[i] + Math.max(0, n - 1) * gap[i]);
  }
  if (box.axis !== -1) return flowBounds(box);
  const sizing = box.children.filter(c => yes(c.node.props.resizeparent));
  box.pushed = sizing.length > 0 && !['container', 'item', 'scrollwidget'].includes(box.node.kind);
  const content = box.pushed ? sizing : box.children;
  return [0, 1].map(axis => largest(content.map(child => {
    if (child.spec[axis].percent) return 0;
    const pos = pair(child.node.props.position)[axis];
    return child.natural[axis] + Math.max(0, number(pos));
  })));
}

function measure(box, env, secondPass) {
  for (const child of [...box.children, ...box.backgrounds, ...box.dividers]) measure(child, env, secondPass);
  const { node, texture, spec } = box;
  const bounds = childBounds(box);
  const target = secondPass && box.w ? box.w : number(spec[0].size, spec[0].max);
  const width = target > 0 ? clamp(target, spec[0].min, spec[0].max) : spec[0].max;
  box.text = measureLabel(box, env, width);
  box.natural = spec.map(({ min, max, size, preferred, percent, policy }, axis) => {
    const dim = axis === 0 ? 'width' : 'height';
    const author = number(preferred ?? size, -1);
    const text = box.text?.[dim] ?? 0;
    // A stretchable panel's background doesn't impose its source texture size.
    const natural = Math.max(bounds[axis], text) + box.pad[axis];
    const fallback = node.kind === 'background' || percent || box.pushed ? 0 : texture?.[dim] || 0;
    // A zero-height textbox can reserve its measured text height outside an explicit layout policy.
    const textHeight = node.kind === 'textbox' && axis === 1 && text > 0 && number(size, -1) === 0
      && preferred == null && policy !== 'fixed' && !fillsSlot(box, axis);
    let value = Math.max(natural, fallback);
    if (!box.pushed && author >= 0 && !textHeight && !yes(node.props.autoresize)) value = author;
    if (node.kind === 'expand') value = 0;
    return clamp(value, min, max);
  });
}

function layoutRow(box, row, extent, local, crossSize, env) {
  const { node, spacing, axis } = box;
  const other = 1 - axis;
  const sizes = row.map(child => extentOf(child, axis, extent[axis], false));
  const slack = extent[axis] - total(sizes, spacing);
  const controls = row.map(child => child.node.kind === 'expand'
    ? { ...child.spec[axis], policy: 'expanding' } : child.spec[axis]);
  allocate(controls, sizes, slack);
  const reverse = yes(node.props.flipdirection) || (axis === 0 && yes(node.props.righttoleft));
  let cursor = reverse ? extent[axis] : 0;
  const rest = extent[axis] - total(sizes, spacing);
  const mainAlign = lower(node.props.layoutanchor);
  if (mainAlign.includes(axis ? 'bottom' : 'right')) cursor += reverse ? -rest : rest;
  else if (mainAlign === 'center' || mainAlign.includes(axis ? 'vcenter' : 'hcenter')) cursor += (reverse ? -rest : rest) / 2;
  for (const [i, child] of row.entries()) {
    const size = [];
    size[axis] = sizes[i];
    size[other] = extentOf(child, other, crossSize, true);
    const start = [...local];
    if (reverse) cursor -= sizes[i];
    start[axis] += cursor + length(pair(child.node.props.position)[axis], extent[axis]);
    start[other] += offset(child, other, crossSize, size[other]);
    arrange(child, start, size, env);
    cursor += reverse ? -spacing : sizes[i] + spacing;
  }
}

function arrangeFlow(box, extent, start, env) {
  const { axis, children, spacing, count, node } = box;
  for (const divider of box.dividers) {
    const size = extent.map((length, i) => extentOf(divider, i, length, false));
    arrange(divider, start.map((pos, i) => pos + offset(divider, i, extent[i], size[i])), size, env);
  }
  const other = 1 - axis;
  const wrap = node.kind === 'flowcontainer' && (yes(node.props.wrap) || number(node.props.wrap_count) > 0);
  const rows = splitRows(children, axis, extent[axis], spacing, count, wrap);
  const local = [...start];
  for (const row of rows) {
    const crossSize = rows.length === 1 ? extent[other] : largest(row.map(c => c.natural[other]));
    layoutRow(box, row, extent, local, crossSize, env);
    local[other] += crossSize + spacing;
  }
}

function arrangeContents(box, start, extent, env) {
  if (box.axis !== -1) return arrangeFlow(box, extent, start, env);
  for (const [index, child] of box.children.entries()) {
    const { grid } = box;
    const slot = grid?.cell ?? extent;
    const pos = grid ? [index % grid.columns, Math.floor(index / grid.columns)] : [0, 0];
    const size = [0, 1].map(axis => {
      // A container overlays its children at their authored positions and sizes.
      const explicit = box.node.kind === 'container' && number(child.spec[axis].size) > 0;
      const requested = extentOf(child, axis, slot[axis], !explicit);
      if (child.node.kind === 'scrollwidget') return Math.max(requested, slot[axis]);
      if (grid && yes(box.node.props.setitemsizefromcell)) return slot[axis];
      return requested;
    });
    const origin = start.map((value, i) => value + pos[i] * (slot[i] + (grid?.gap[i] ?? 0))
      + offset(child, i, slot[i], size[i]));
    arrange(child, origin, size, env);
  }
}

function arrange(box, [x, y], [w, h], env) {
  if (box.axis !== -1 && yes(box.node.props.wrap) && !box[dimensions[box.axis]]) env.reflow = true;
  Object.assign(box, { x, y, w, h });
  const { inset, pad } = box;
  const start = [x + inset.left, y + inset.top];
  const extent = [clamp(w - pad[0]), clamp(h - pad[1])];
  if (box.text && Math.abs(box.measured - extent[0]) > 0.5) {
    box.text = measureLabel(box, env, w);
    env.reflow = true;
  }
  for (const bg of box.backgrounds) {
    const m = bg.inset;
    const size = [clamp(w + bg.pad[0]), clamp(h + bg.pad[1])];
    arrange(bg, [x - m.left, y - m.top], size, env);
  }
  arrangeContents(box, start, extent, env);
}

export function flattenBoxes(root) {
  const boxes = [];
  function visit(box) {
    boxes.push(box);
    box.backgrounds.forEach(visit);
    box.dividers.forEach(visit);
    box.children.forEach(visit);
  }
  visit(root);
  return boxes;
}

function inspect(box, report) {
  const { node, text, pad, w, h } = box;
  if (text && (text.width > w - pad[0] + 1 || text.height > h - pad[1] + 1)) {
    const code = node.props.elide && node.props.elide !== 'none' ? 'text-elided' : 'text-clipped';
    report(box, code, 'Text requires ' + Math.ceil(text.width + pad[0]) + ' × ' + (text.height + pad[1])
      + ', available ' + Math.round(w) + ' × ' + Math.round(h));
  }
  if (text && node.text.length > 16000) report(box, 'text-budget', 'Only the first 16,000 characters fit the preview budget.');
  if (box.grid) report(box, 'grid-estimate', 'Grid cell packing is an estimate.');
  if (box.scroll) {
    const bottom = largest(box.children.map(c => c.y + c.h));
    box.scrollMax = Math.max(0, bottom - box.y - h + box.inset.bottom);
  }
  if (!w || !h) return;
  for (const prop of ['size', 'position', 'minimumsize', 'maximumsize']) {
    if (pair(node.props[prop]).some(v => typeof v === 'string' && /^[@[]/.test(v))) {
      report(box, 'dynamic-geometry', 'Unresolved ' + prop + ' on ' + node.type);
    }
  }
}

// Resolve intrinsic content before percentages. A final width-aware measure lets
// wrapped labels push their height back up through auto-sized containers.
export function layoutGui(node, { context, textures, fonts, viewport = [1920, 1080] }) {
  const env = { context, textures, fonts };
  const root = describe(node, env);
  const diagnostics = [];
  const report = (box, code, message) => {
    if (diagnostics.length < 250) diagnostics.push({ code, message, file: box.node.file, line: box.node.line, box });
  };
  for (const pass of [0, 1]) {
    env.reflow = false;
    measure(root, env, pass);
    const size = dimensions.map((_, i) => extentOf(root, i, viewport[i], true));
    if (!size[0] || !size[1]) {
      if (!pass) report(root, 'size-estimate', 'No intrinsic root size. Using viewport for unspecified dimensions.');
      size.forEach((v, i) => { if (!v) size[i] = viewport[i]; });
    }
    arrange(root, [0, 0], size, env);
    if (!env.reflow) break;
  }
  const boxes = flattenBoxes(root);
  for (const box of boxes) inspect(box, report);
  return { root, boxes, diagnostics };
}
