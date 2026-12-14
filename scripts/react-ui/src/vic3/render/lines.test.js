import { describe, expect, it, vi } from 'vitest';
import { compileGui } from '../compiler/index.js';
import { paintGui } from './paint.js';

function compile(text) {
  const gui = compileGui([{ path: 'gui/constellation.gui', text }]);
  return gui.expand(gui.roots.find(entry => entry.name === 'constellation').id);
}

function box(kind, x, y, w, h, { props = {}, children = [], scrollMax = 0, clip = false } = {}) {
  const inset = { left: 0, right: 0, top: 0, bottom: 0 };
  return { node: { kind, props }, x, y, w, h, inset, backgrounds: [], dividers: [], children, scrollMax, clip };
}

function canvasFixture() {
  const context = {
    globalAlpha: 1, scale: vi.fn(), save: vi.fn(), restore: vi.fn(), beginPath: vi.fn(),
    rect: vi.fn(), clip: vi.fn(), translate: vi.fn(), moveTo: vi.fn(), lineTo: vi.fn(), stroke: vi.fn(),
  };
  const textures = { draw: vi.fn(() => true) };
  return { canvas: { getContext: () => context }, context, textures };
}

describe('Vic3 static GUI lines', () => {
  it('expands point pairs through a type override with lexical coordinates', () => {
    const { root, diagnostics } = compile(`
      @left = 23
      types connections {
        type connection = line {
          block "path" { points = { { 0 0 } { 0 0 } } }
        }
      }
      widget = {
        name = constellation
        connection = {
          @top = -100
          blockoverride "path" { points = { { @left 20 } { @left @top } } }
        }
      }
    `);

    expect(diagnostics).toEqual([]);
    expect(root.children).toHaveLength(1);
    expect(root.children[0]).toMatchObject({
      kind: 'line', props: { points: [['23', '20'], ['23', '-100']] }, children: [],
    });
  });

  it('reports malformed point pairs and caps long paths', () => {
    const invalid = compile('widget = { name = constellation line = { points = { { 0 0 } { 1 } } } }');
    expect(invalid.root.children[0].props.points).toEqual([]);
    expect(invalid.diagnostics[0]).toMatchObject({ code: 'syntax', file: 'gui/constellation.gui' });

    const valid = compile(`widget = { name = constellation line = { points = { ${'{ 0 0 } '.repeat(300)} } } }`);
    expect(valid.root.children[0].props.points).toHaveLength(256);
    expect(valid.diagnostics[0]).toMatchObject({ code: 'expansion_limit' });
  });

  it('draws a line from its local coordinates through the parent scroll clip', () => {
    const { canvas, context, textures } = canvasFixture();
    const line = box('line', 25, 90, 0, 0, {
      props: { points: [['23', '20'], ['23', '-100']], width: '4', alpha: '0.8', texture: 'line.dds' },
    });
    const scroller = box('scrollarea', 15, 20, 100, 60, { clip: true, scrollMax: 60, children: [line] });
    const root = box('widget', 0, 0, 125, 100, { children: [scroller] });

    paintGui(canvas, { root, textures }, new Map([[scroller, 30]]));

    expect(context.rect).toHaveBeenCalledWith(15, 20, 100, 60);
    expect(context.translate.mock.calls).toEqual([[0, -30], [0, 30]]);
    expect(context.clip.mock.invocationCallOrder[0]).toBeLessThan(context.stroke.mock.invocationCallOrder[0]);
    expect(context.translate.mock.invocationCallOrder[0]).toBeLessThan(context.stroke.mock.invocationCallOrder[0]);
    expect(context.moveTo).toHaveBeenCalledWith(48, 110);
    expect(context.lineTo).toHaveBeenCalledWith(48, -10);
    expect(context.lineWidth).toBe(4);
    expect(context.stroke).toHaveBeenCalledTimes(1);
    expect(textures.draw.mock.calls.some(([, node]) => node.kind === 'line')).toBe(false);
  });

  it('does not draw line textures or invented paths for runtime geometry', () => {
    const { canvas, context, textures } = canvasFixture();
    const line = box('line', 0, 0, 20, 20, { props: { points: '[GetPoints]', texture: 'line.dds' } });
    paintGui(canvas, { root: line, textures });

    expect(context.stroke).not.toHaveBeenCalled();
    expect(textures.draw).not.toHaveBeenCalled();
  });
});
