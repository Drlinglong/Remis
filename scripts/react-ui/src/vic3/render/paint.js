import { drawText } from './text.js';
import { drawLine } from './lines.js';
import { clamp, number } from './geometry.js';

const MAX_PAINTED_LINE_POINTS = 8192;

function marker(ctx, box, name) {
  const { x, y, w, h } = box;
  if (!w || !h) return;
  ctx.save();
  ctx.strokeStyle = '#deb779a6';
  ctx.fillStyle = '#291c1280';
  ctx.setLineDash([5, 5]);
  ctx.fillRect(x, y, w, h);
  ctx.strokeRect(x, y, w, h);
  ctx.font = '14px system-ui';
  ctx.fillStyle = '#e4cda5';
  ctx.textAlign = 'center';
  if (w > 40 && h > 20) ctx.fillText(name.slice(0, 60), x + w / 2, y + h / 2, w - 12);
  ctx.restore();
}

function drawBar(ctx, box, textures, scroll) {
  const bar = box.bars.find(c => c.kind === 'scrollbar_vertical')?.children.find(c => c.kind === 'scrollbar');
  if (!bar || !box.scrollMax || box.node.props.scrollbarpolicy_vertical === 'always_off') return;
  const piece = kind => bar.children.filter(c => c.kind === kind)
    .flatMap(c => c.children).find(c => c.props.texture);
  const width = number(bar.props.min_width, 8);
  const x = box.x + box.w - width;
  const height = Math.min(box.h, Math.max(30, box.h * box.h / (box.h + box.scrollMax)));
  const top = box.y + (box.h - height) * scroll / box.scrollMax;
  const draw = (kind, y, h, color) => {
    const node = piece(kind);
    if (node && textures.draw(ctx, node, x, y, width, h)) return;
    ctx.fillStyle = color;
    ctx.fillRect(x, y, width, h);
  };
  draw('track', box.y, box.h, '#191713');
  draw('slider', top, height, '#b3996c');
}

function intersection(a, b) {
  const x = Math.max(a.x, b.x);
  const y = Math.max(a.y, b.y);
  return { x, y, w: Math.min(a.x + a.w, b.x + b.w) - x, h: Math.min(a.y + a.h, b.y + b.h) - y };
}

// Record clipped rectangles in screen order so pointing at a painted control
// resolves to its source even when a scrollwidget has moved.
export function paintGui(canvas, scene, scrolls = new Map()) {
  const { root, textures } = scene;
  const ctx = canvas.getContext('2d');
  const ratio = Math.min(1, 4096 / Math.max(root.w, root.h));
  canvas.width = Math.max(1, Math.round(root.w * ratio));
  canvas.height = Math.max(1, Math.round(root.h * ratio));
  ctx.scale(ratio, ratio);
  const hits = [];
  let pixelCost = 0;
  let pointsDrawn = 0;
  let limited = false;

  function visit(box, clip, dy, scrollParent) {
    const { node, x, y, w, h } = box;
    const alpha = clamp(number(node.props.alpha, 1), 0, 1);
    if (!alpha || limited) return;
    if (node.kind === 'line') {
      if (Array.isArray(node.props.points)) pointsDrawn += node.props.points.length;
      if (pointsDrawn > MAX_PAINTED_LINE_POINTS) limited = true;
      else drawLine(ctx, box, alpha);
      return;
    }
    const visible = intersection(clip, { x, y: y - dy, w, h });
    const inside = visible.w > 0 && visible.h > 0;
    if (!inside && box.clip) return;
    const scroller = box.scrollMax ? box : scrollParent;
    if (inside) hits.push({ box, scroller, ...visible });
    ctx.save();
    ctx.globalAlpha *= alpha;
    for (const bg of box.backgrounds) visit(bg, clip, dy, scroller);
    for (const divider of box.dividers) visit(divider, clip, dy, scroller);
    if (inside) {
      if (node.props.texture) pixelCost += w * h;
      if (pixelCost > 100_000_000) limited = true;
      const painted = !limited && textures.draw(ctx, node, x, y, w, h);
      if (!painted && (node.placeholder || node.props.texture)) {
        marker(ctx, box, String(node.props.video || node.placeholder || node.props.texture));
      }
    }
    if (box.clip) {
      ctx.beginPath();
      ctx.rect(x, y, w, h);
      ctx.clip();
    }
    const scroll = clamp(scrolls.get(box) ?? 0, 0, box.scrollMax || 0);
    if (scroll) ctx.translate(0, -scroll);
    for (const child of box.children) visit(child, box.clip ? visible : clip, dy + scroll, scroller);
    if (scroll) ctx.translate(0, scroll);
    if (inside) {
      drawText(ctx, box, textures);
      if (box.scroll) drawBar(ctx, box, textures, scroll);
    }
    ctx.restore();
  }
  visit(root, root, 0, null);
  return { hits, limited, ratio };
}

export function pick(hits, x, y) {
  let best;
  for (const hit of hits) {
    if (x < hit.x || y < hit.y || x > hit.x + hit.w || y > hit.y + hit.h) continue;
    if (!best || hit.w * hit.h <= best.w * best.h || hit.box.node.text) best = hit;
  }
  return best;
}
