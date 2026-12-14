import { describe, expect, it, vi } from 'vitest'
import { drawText, prepareText } from './text.js'

describe('Vic3 preview text', () => {
  it('uses nested styles and restores the enclosing style at each closing marker', () => {
    const context = { measureText: vi.fn(text => ({ width: [...text].length * 4 })) }
    const node = { text: '#bold A #italic B#! C#! D', props: { fontsize: '10', default_format: '#gold' } }
    const layout = prepareText(context, node, 'serif', 200)

    expect(layout).toMatchObject({ width: 28, height: 14 })
    expect(layout.lines[0].runs.map(({ text, style }) => [text, Boolean(style.bold), Boolean(style.italic), style.color])).toEqual([
      ['A ', true, false, '#e3c47b'], ['B', true, true, '#e3c47b'],
      [' C', true, false, '#e3c47b'], [' D', false, false, '#e3c47b'],
    ])
  })

  it('wraps Chinese text by glyph and preserves explicit line breaks', () => {
    const context = { measureText: text => ({ width: [...text].length * 4 }) }
    const node = { text: '山海森林\\n云', props: { multiline: 'yes', fontsize: '10' } }
    const layout = prepareText(context, node, 'serif', 8)

    expect(layout.lines.map(line => line.runs.map(run => run.text).join(''))).toEqual(['山海', '森林', '云'])
    expect(layout).toMatchObject({ width: 8, height: 42 })
  })

  it('shrinks a single line down to its fitting size and respects the requested minimum', () => {
    const context = {
      measureText(text) { return { width: [...text].length * Number.parseInt(this.font, 10) / 2 } },
    }
    const node = { text: 'ABCD', props: { fontsize: '20', fontsize_min: '10' } }

    expect(prepareText(context, node, 'serif', 28)).toMatchObject({ size: 14, width: 28 })
    expect(prepareText(context, node, 'serif', 12)).toMatchObject({ size: 10, width: 20 })
  })

  it.each([['left', '…DE'], ['right', 'AB…']])('draws %s elision in the aligned text clip', (mode, rendered) => {
    const context = {
      measureText: text => ({ width: [...text].length * 10 }),
      save: vi.fn(), restore: vi.fn(), beginPath: vi.fn(), rect: vi.fn(), clip: vi.fn(), fillText: vi.fn(),
    }
    const node = { kind: 'textbox', text: 'ABCDE', props: { fontsize: '10', align: 'hcenter|bottom', elide: mode } }
    const text = prepareText(context, node, 'serif', 30)

    drawText(context, { x: 5, y: 6, w: 36, h: 24, inset: { left: 3, right: 3, top: 2, bottom: 2 }, node, text })

    expect(context.rect).toHaveBeenCalledWith(8, 8, 30, 20)
    expect(context.clip).toHaveBeenCalledOnce()
    expect(context.fillText).toHaveBeenCalledExactlyOnceWith(rendered, 8, 21)
    expect(context.restore).toHaveBeenCalledOnce()
  })
})
