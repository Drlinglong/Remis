export const LIMIT = 8192;
export const yes = value => /^(yes|true|1)$/i.test(String(value));
export const lower = value => String(value ?? '').toLowerCase();
export const clamp = (n, min = 0, max = LIMIT) => Math.min(max, Math.max(min, n));
export const number = (v, fallback = 0) => Number.isFinite(Number(v)) ? clamp(Number(v), -LIMIT, LIMIT) : fallback;
export const pair = value => Array.isArray(value) ? value : [value, value];

export function length(value, extent, fallback = 0) {
  if (typeof value === 'string' && value.endsWith('%')) return extent * number(value.slice(0, -1)) / 100;
  return number(value, fallback);
}

export function insets(props) {
  const [x, y] = pair(props.margin);
  return {
    left: number(props.margin_left ?? x), right: number(props.margin_right ?? x),
    top: number(props.margin_top ?? y), bottom: number(props.margin_bottom ?? y),
  };
}

export function axisSettings(props, axis) {
  const vertical = !!axis;
  const name = vertical ? 'height' : 'width';
  const direction = vertical ? 'vertical' : 'horizontal';
  const size = pair(props.size)[axis] ?? props[name];
  const preferred = pair(props.preferredsize)[axis];
  const min = clamp(number(props['min_' + name] ?? pair(props.minimumsize)[axis]));
  const ceiling = number(props['max_' + name] ?? pair(props.maximumsize)[axis], -1);
  const max = ceiling < 0 ? LIMIT : clamp(ceiling, min);
  const stretch = number(props['layoutstretchfactor_' + direction], 1);
  return {
    min, max, size, preferred, percent: String(size).endsWith('%'),
    policy: lower(props['layoutpolicy_' + direction]), stretch: Math.max(0, stretch),
  };
}

export function anchor(value, axis) {
  const flags = lower(value).split('|');
  if (flags.includes(axis ? 'bottom' : 'right')) return 1;
  if (flags.includes('center') || flags.includes(axis ? 'vcenter' : 'hcenter')) return 0.5;
  return 0;
}

export function offset(box, axis, extent, size) {
  const p = box.node.props;
  const parent = p.parentanchor || p.layoutanchor;
  const widget = p.widgetanchor ?? parent;
  const pos = pair(p.position)[axis];
  return anchor(parent, axis) * extent - anchor(widget, axis) * size + length(pos, extent);
}

const grow = new Set(['expanding', 'growing', 'minimumexpanding']);
const shrink = new Set(['expanding', 'shrinking', 'preferred']);

export function fillsSlot(box, axis) {
  return grow.has(box.spec[axis].policy) || Boolean(box.childFill?.[axis]);
}

// A child that reaches a min/max boundary drops out of the next allocation.
export function allocate(controls, sizes, remaining) {
  const policies = remaining < 0 ? shrink : grow;
  let active = controls.map((_, i) => i).filter(i => policies.has(controls[i].policy) && controls[i].stretch);
  while (Math.abs(remaining) > 0.01 && active.length) {
    const total = active.reduce((sum, i) => sum + controls[i].stretch, 0);
    const unit = remaining / total;
    const rest = [];
    for (const i of active) {
      const { min, max, stretch } = controls[i];
      const next = sizes[i] + unit * stretch;
      const value = clamp(next, min, max);
      remaining -= value - sizes[i];
      sizes[i] = value;
      if (value === next) rest.push(i);
    }
    if (active.length === rest.length) break;
    active = rest;
  }
  return sizes;
}

export function flowAxis(node) {
  const { kind, props } = node;
  if (!['hbox', 'vbox', 'flowcontainer', 'overlappingitembox', 'list'].includes(kind)) return -1;
  return Number(lower(props.direction || (kind === 'vbox' ? 'vertical' : 'horizontal')) === 'vertical');
}

export function extentOf(box, axis, available, free) {
  const spec = box.spec[axis];
  let size = box.natural[axis];
  if (spec.percent) size = length(spec.size, available);
  else if (free && (fillsSlot(box, axis) || (box.layoutBox && !spec.size && !spec.policy))) {
    size = available;
  }
  return clamp(size, spec.min, spec.max);
}

export function splitRows(children, axis, extent, gap, count, wrap) {
  const rows = [];
  let row = [];
  let used = 0;
  for (const child of children) {
    const size = extentOf(child, axis, extent, false);
    if (row.length && ((count > 0 && row.length >= count) || (wrap && used + gap + size > extent))) {
      rows.push(row);
      row = [];
      used = 0;
    }
    used += size + (row.length ? gap : 0);
    row.push(child);
  }
  if (row.length) rows.push(row);
  return rows;
}

export function gridSpec(node, children) {
  const { props } = node;
  const cell = [number(props.addcolumn), number(props.addrow)];
  const gap = pair(props.spacing).map(v => number(v));
  for (const axis of [0, 1]) {
    if (cell[axis] <= 0) cell[axis] = Math.max(1, ...children.map(c => c.natural[axis]));
  }
  const count = number(props.maxhorizontalslots ?? props.datamodel_wrap ?? props.wrap_count);
  const columns = Math.max(1, Math.floor(count || ((number(pair(props.size)[0]) + gap[0])
    / Math.max(1, cell[0] + gap[0]))));
  const rows = Math.ceil(children.length / columns);
  return { cell, gap, columns, rows };
}
