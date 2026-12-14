// One set of runs for measurement and painting. Canvas metrics must be taken
// after the selected language's FontFaces have finished loading.
import { inlineIcon, MAX_PREVIEW_TEXT, TEXT_ICON } from './textIcons.js';

const colors = {
  white: '#f0f2e0', variable: '#f0f2e0', v: '#f0f2e0', header: '#f0f2e0',
  grey: '#aaa097', lore: '#bdb3a7', darker_white: '#c2bdb8',
  red: '#e05757', n: '#e05757', negative_value: '#e05757',
  green: '#79b867', p: '#79b867', positive_value: '#79b867',
  yellow: '#fff7a8', y: '#fff7a8', blue: '#69abbd', b: '#69abbd',
  gold: '#e3c47b', tooltip_header: '#f4ebcf', t: '#f4ebcf',
};
const strong = new Set(['header', 'h1', 'bold', 'extrabold', 'variable', 'v', 'p', 'n', 't']);
const tag = /#!|#([\w_+-]+(?:;[\w_+-]+)*)[ \t]/g;
const words = /\n|[^\S\n]+|[\p{Script=Latin}\p{Script=Cyrillic}\p{Number}'’-]+|./gu;
const iconWords = new RegExp(`${TEXT_ICON.source}|${words.source}`, words.flags);

function styled(base, spec) {
  const style = { ...base };
  for (const key of spec.toLowerCase().split(';')) {
    if (strong.has(key)) style.bold = true;
    if (key === 'italic' || key === 'i') style.italic = true;
    if (Object.hasOwn(colors, key)) style.color = colors[key];
  }
  return style;
}

function spans(text, props) {
  const stack = [styled({ color: '#efe9d7' }, String(props.default_format ?? '').replace(/^#/, ''))];
  const out = [];
  let start = 0;
  for (const match of text.matchAll(tag)) {
    if (match.index > start) out.push({ ...stack.at(-1), text: text.slice(start, match.index) });
    if (match[1]) stack.push(styled(stack.at(-1), match[1]));
    else if (stack.length > 1) stack.pop();
    start = match.index + match[0].length;
  }
  if (start < text.length) out.push({ ...stack.at(-1), text: text.slice(start) });
  return out;
}

function fontSpec(style, size, family) {
  return (style.italic ? 'italic ' : '') + (style.bold ? 'bold ' : '') + size + 'px ' + family;
}

function wrap(ctx, styledSpans, size, family, limit, multi, icons) {
  const lines = [];
  const lineHeight = Math.ceil(size * 1.32);
  let middle = lineHeight / 2;
  let descent = middle;
  let width = 0;
  let runs = [];
  function finish() {
    lines.push({ width, runs, middle, height: middle + descent });
    width = 0;
    runs = [];
    middle = descent = lineHeight / 2;
  }
  function append(text, advance, style, icon = null) {
    if (multi && width > 0 && width + advance > limit + 0.01) {
      finish();
      if (!text.trim()) return;
    }
    const last = runs.at(-1);
    if (icon) {
      middle = Math.max(middle, -icon.y);
      descent = Math.max(descent, icon.y + icon.height);
      runs.push({ style, text, width: advance, icon });
    } else if (last?.style === style && !last.icon) {
      last.text += text;
      last.width += advance;
    } else runs.push({ style, text, width: advance });
    width += advance;
  }

  function appendWord(word, style) {
    if (word === '\n') { finish(); return; }
    const advance = ctx.measureText(word).width;
    if (multi && advance > limit && word.length > 1) {
      for (const c of word) append(c, ctx.measureText(c).width, style);
    } else append(word, advance, style);
  }

  for (const style of styledSpans) {
    ctx.font = fontSpec(style, size, family);
    for (const word of style.text.match(icons ? iconWords : words) ?? []) {
      if (icons && word.startsWith('@') && word.endsWith('!')) {
        const icon = inlineIcon(icons.get(word.slice(1, -1).toLowerCase()), size);
        if (icon) append(word, icon.width + Math.max(0, icon.x), style, icon);
        else for (const part of word.match(words) ?? []) appendWord(part, style);
      } else appendWord(word, style);
    }
  }
  finish();
  return { size, family, lines, lineHeight, width: Math.max(...lines.map(line => line.width)),
    height: Math.ceil(lines.reduce((height, line) => height + line.height, 0)) };
}

export function prepareText(ctx, node, family, width) {
  const { props } = node;
  const text = String(node.text ?? '').slice(0, MAX_PREVIEW_TEXT).replace(/\r|\\n/g, c => c === '\r' ? '' : '\n');
  if (!text) return null;
  const size = Math.max(5, Math.min(160, Number(props.fontsize) || 17));
  const min = Math.max(5, Math.min(size, Number(props.fontsize_min) || size));
  const multi = String(props.multiline).toLowerCase() === 'yes';
  const chunks = spans(text, props);
  const limit = Math.max(1, width);
  let layout = wrap(ctx, chunks, size, family, limit, multi, node.textIcons);
  if (!multi && layout.width > limit && min < size) {
    const fit = Math.max(min, Math.floor(size * limit / layout.width));
    layout = wrap(ctx, chunks, fit, family, limit, multi, node.textIcons);
  }
  return layout;
}

function elide(ctx, line, available, mode, { family, size }) {
  const reverse = mode === 'left';
  const runs = reverse ? line.runs.slice().reverse() : line.runs;
  const out = [];
  let width = 0;
  for (const run of runs) {
    ctx.font = fontSpec(run.style, size, family);
    const ellipsis = ctx.measureText('…').width;
    if (width + run.width + ellipsis <= available) {
      width += run.width;
      out.push(run);
      continue;
    }
    const chars = run.icon ? [] : [...run.text];
    let text = '';
    let advance = ellipsis;
    for (const ch of reverse ? chars.reverse() : chars) {
      const next = ctx.measureText(ch).width;
      if (width + advance + next > available) break;
      text = reverse ? ch + text : text + ch;
      advance += next;
    }
    out.push({ style: run.style, text: reverse ? '…' + text : text + '…', width: advance });
    width += advance;
    break;
  }
  return { ...line, runs: reverse ? out.reverse() : out, width };
}

function paintRun(ctx, run, layout, textures, x, y) {
  const { icon, style, text, width } = run;
  if (icon && textures?.draw(ctx, icon.node, x + icon.x, y + icon.y, icon.width, icon.height)) return;
  ctx.font = fontSpec(style, layout.size, layout.family);
  ctx.fillStyle = style.color;
  if (icon) ctx.fillText(text, Math.round(x), Math.round(y), width);
  else ctx.fillText(text, Math.round(x), Math.round(y));
}

export function drawText(ctx, box, textures) {
  const { node, text: layout, inset } = box;
  const width = box.w - inset.left - inset.right;
  const height = box.h - inset.top - inset.bottom;
  if (!layout || width <= 0 || height <= 0) return;
  const { align, elide: mode } = node.props;
  const flags = String(align || (node.kind === 'button' ? 'center' : '')).toLowerCase().split('|');
  const center = flags.includes('center') || flags.includes('[geteventoptiontextalignment]');
  const cx = center || flags.includes('hcenter');
  const cy = center || flags.includes('vcenter') || (!flags.includes('top') && !flags.includes('bottom') && layout.lines.length === 1);
  const left = box.x + inset.left;
  const top = box.y + inset.top;
  let y = top + Math.max(0, height - layout.height) * (cy ? 0.5 : Number(flags.includes('bottom')));
  ctx.save();
  ctx.beginPath();
  ctx.rect(left, top, width, height);
  ctx.clip();
  ctx.textBaseline = 'middle';
  ctx.shadowColor = 'rgba(0,0,0,.9)';
  ctx.shadowBlur = 2;
  ctx.shadowOffsetY = 1;
  for (let line of layout.lines) {
    if (y >= top + height) break;
    if (line.width > width && mode && mode !== 'none') line = elide(ctx, line, width, mode, layout);
    let x = left + Math.max(0, width - line.width) * (cx ? 0.5 : Number(flags.includes('right')));
    for (const run of line.runs) {
      paintRun(ctx, run, layout, textures, x, y + line.middle);
      x += run.width;
    }
    y += line.height;
  }
  ctx.restore();
}
