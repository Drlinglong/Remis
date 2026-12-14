import { clamp, number, yes } from './geometry.js';
import { colorOf } from '../textures/sprites.js';

const STROKE_COLOR = '#bdb3a7';

function strokeColor(color) {
  if (!Array.isArray(color)) return STROKE_COLOR;
  const [red, green, blue, alpha] = colorOf(color);
  return `rgba(${Math.round(red * 255)}, ${Math.round(green * 255)}, ${Math.round(blue * 255)}, ${alpha})`;
}

export function drawLine(ctx, { node, x, y }, alpha) {
  const { points, width, color, tintcolor, line_cap: lineCap } = node.props;
  if (!Array.isArray(points) || points.length < 2) return;
  const lineWidth = clamp(number(width, 1), 0, 64);
  if (!lineWidth) return;
  const coordinates = points.map(point => point.map(value => number(value, NaN)));
  if (coordinates.some(([px, py]) => !Number.isFinite(px) || !Number.isFinite(py))) return;

  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.lineWidth = lineWidth;
  ctx.lineJoin = 'round';
  ctx.lineCap = yes(lineCap) ? 'round' : 'butt';
  ctx.strokeStyle = strokeColor(color ?? tintcolor);
  ctx.beginPath();
  const [[startX, startY], ...remaining] = coordinates;
  ctx.moveTo(x + startX, y + startY);
  for (const [px, py] of remaining) ctx.lineTo(x + px, y + py);
  ctx.stroke();
  ctx.restore();
}
