import { describe, expect, it, vi } from 'vitest'
import { layoutGui } from './layout.js'
import { paintGui, pick } from './paint.js'

const widget = (kind, name, props = {}, children = [], text) => ({
  kind, type: kind, name, props, children, text, file: 'gui/composition.gui', line: 7,
})

const geometry = ({ x, y, w, h }) => [x, y, w, h]
const vector = (...values) => values.map(String)
const measureText = text => ({ width: [...text].length * 10 })

function canvasFixture() {
  const context = {
    globalAlpha: 1, scale: vi.fn(), save: vi.fn(), restore: vi.fn(), beginPath: vi.fn(),
    rect: vi.fn(), clip: vi.fn(), translate: vi.fn(), fillText: vi.fn(), measureText,
  }
  const textures = { size: vi.fn(), draw: vi.fn(() => true) }
  return { canvas: { getContext: () => context }, context, textures }
}

describe('Vic3 preview layout', () => {
  it('gives an auto-sized header a natural width even with a percentage textbox', () => {
    const label = widget('textbox', 'caption', { size: vector('100%', '100%'), autoresize: 'yes' }, [], 'Title')
    const header = widget('widget', 'header', { size: vector(300, 40) }, [
      widget('flowcontainer', 'heading', { parentanchor: 'center' }, [label]),
    ])
    const { boxes } = layoutGui(header, { context: { measureText } })
    expect(boxes.at(-1).w).toBe(50)
    expect(boxes.at(-1).h).toBeGreaterThan(0)
  })

  it('draws a zero-width divider without moving the contents below the panel', () => {
    const border = widget('widget', 'divider', { size: vector(0, '100%') }, [
      widget('icon', 'rule', { size: vector(2, '100%'), parentanchor: 'center' }),
    ])
    const card = widget('widget', 'card', { size: vector(340, 620) })
    const panel = widget('flowcontainer', 'panel', { direction: 'vertical' }, [border, card])
    expect(layoutGui(panel, {}).boxes.map(geometry)).toEqual([
      [0, 0, 340, 620], [0, 0, 0, 620], [-1, 0, 2, 620], [0, 0, 340, 620],
    ])
  })

  it('includes a wrapped row in the natural height of a fixed-width flow', () => {
    const children = [10, 18].map(h => widget('widget', 'entry', { size: vector(48, h) }))
    const flow = widget('flowcontainer', 'actions', {
      size: vector(100, -1), margin: vector(5, 4), spacing: '6', wrap: 'yes',
    }, children)
    expect(layoutGui(flow, {}).boxes.map(geometry)).toEqual([
      [0, 0, 100, 42], [5, 4, 48, 10], [5, 20, 48, 18],
    ])
  })

  it('places nested percentages relative to the immediate inner box and both anchors', () => {
    const button = widget('button', 'run', {
      size: vector('40%', '50%'), parentanchor: 'center', widgetanchor: 'right|bottom',
      position: vector(-2, 3),
    })
    const panel = widget('container', 'tools', {
      size: vector('50%', '60%'), parentanchor: 'right|bottom', widgetanchor: 'center',
      position: vector('-25%', '-25%'), margin_left: '5', margin_right: '15', margin_top: '7', margin_bottom: '3',
    }, [button])
    const window = widget('window', 'main', {
      size: vector(240, 160), margin: vector(10, 8), margin_left: '20', margin_bottom: '12',
    }, [panel])

    const layout = layoutGui(window, {})

    expect(layout.boxes.map(geometry)).toEqual([
      [0, 0, 240, 160], [125, 71, 105, 84], [136.5, 81, 34, 37],
    ])
    expect(layout.diagnostics).toEqual([])
  })

  it('redistributes box slack after the first control reaches its maximum', () => {
    const title = widget('widget', 'title', {
      preferredsize: vector(20, 10), minimumsize: vector(15, 10), maximumsize: vector(30, 30),
      parentanchor: 'bottom', layoutpolicy_horizontal: 'expanding', layoutstretchfactor_horizontal: '2',
    })
    const action = widget('widget', 'action', {
      size: vector(30, 20), layoutpolicy_horizontal: 'expanding', layoutpolicy_vertical: 'expanding',
    })
    const badge = widget('widget', 'badge', { size: vector(20, 10), parentanchor: 'bottom' })
    const box = widget('hbox', 'row', { size: vector(140, 60), margin: vector(10, 5), spacing: '10' }, [title, action, badge])

    expect(layoutGui(box, {}).boxes.map(geometry)).toEqual([
      [0, 0, 140, 60], [10, 45, 30, 10], [50, 5, 50, 50], [110, 45, 20, 10],
    ])
  })

  it('passes available cross-axis space through unsized containers to an expanding label', () => {
    const label = widget('textbox', 'caption', {
      size: vector(62, 0), layoutpolicy_vertical: 'expanding', margin: vector(2, 2), fontsize: '10',
    }, [], 'Type')
    const wrapper = widget('container', 'label group', {}, [widget('container', 'label slot', {}, [label])])
    const button = widget('button', 'apply', { size: vector(30, 24) })
    const row = widget('hbox', 'filter', { size: vector(110, 36), margin: vector(2, 2), spacing: '2' }, [wrapper, button])

    const { boxes, diagnostics } = layoutGui(row, { context: { measureText } })

    expect(boxes.map(geometry)).toEqual([
      [0, 0, 110, 36], [2, 2, 62, 32], [2, 2, 62, 32], [2, 2, 62, 32], [66, 2, 30, 24],
    ])
    expect(diagnostics).toEqual([])
  })

  it('keeps a dimensioned button clear of a separately positioned control inside a container', () => {
    const clear = widget('button', 'clear', {
      size: vector(129, 37), layoutpolicy_horizontal: 'expanding', layoutpolicy_vertical: 'expanding',
    })
    const checkbox = widget('widget', 'option', { position: vector(200, 0), size: vector(100, 30) })
    const group = widget('container', 'filter controls', {}, [clear, checkbox])

    expect(layoutGui(group, {}).boxes.map(geometry)).toEqual([
      [0, 0, 300, 37], [0, 0, 129, 37], [200, 0, 100, 30],
    ])
  })

  it('uses the natural height of a textbox when its width is supplied and its height is zero', () => {
    const checkbox = widget('widget', 'option', { size: vector(30, 30) })
    const props = { size: vector(60, 0), parentanchor: 'vcenter', autoresize: 'no', fontsize: '10' }
    const caption = widget('textbox', 'caption', props, [], 'Option')
    const fixed = widget('textbox', 'fixed', { ...props, layoutpolicy_vertical: 'fixed' }, [], 'Hidden')
    const row = widget('flowcontainer', 'option group', { spacing: '5' }, [checkbox, caption, fixed])

    expect(layoutGui(row, { context: { measureText } }).boxes.map(geometry)).toEqual([
      [0, 0, 160, 30], [0, 0, 30, 30], [35, 8, 60, 14], [100, 15, 60, 0],
    ])
  })

  it('wraps a right-to-left flow by count, measuring each row before applying its margins', () => {
    const children = [[38, 10], [35, 18], [60, 9]].map(([w, h], index) => (
      widget('button', String(index), { size: vector(w, h) })
    ))
    const flow = widget('flowcontainer', 'actions', {
      size: vector(100, -1), margin: vector(5, 4), spacing: '6', wrap_count: '2', righttoleft: 'yes',
    }, children)

    expect(layoutGui(flow, {}).boxes.map(geometry)).toEqual([
      [0, 0, 100, 41], [57, 4, 38, 10], [16, 4, 35, 18], [35, 28, 60, 9],
    ])
  })

  it('remeasures auto-height ancestors after assigning a narrower label width', () => {
    const label = widget('textbox', 'readout', { size: vector('100%', -1), multiline: 'yes', fontsize: '10' }, [], 'ABCDEFGHIJKL')
    const dialog = widget('window', 'main', { size: vector(80, -1) }, [
      widget('vbox', 'stack', { size: vector('100%', -1) }, [label]),
    ])

    const layout = layoutGui(dialog, { context: { measureText } })

    expect(layout.boxes.map(geometry)).toEqual([[0, 0, 80, 28], [0, 0, 80, 28], [0, 0, 80, 28]])
    expect(layout.boxes.at(-1).text.lines.map(line => line.width)).toEqual([80, 40])
    expect(layout.diagnostics).toEqual([])
  })

  it('reports insufficient text area with the label source and distinguishes elision from clipping', () => {
    const props = { size: vector(25, 25), margin: vector(2, 1), fontsize: '10' }
    const dialog = widget('window', 'main', { size: vector(60, 35) }, [
      widget('textbox', 'clipped', props, [], 'ORBIT'),
      widget('textbox', 'elided', { ...props, position: vector(30, 0), elide: 'right' }, [], 'ORBIT'),
    ])

    const { diagnostics } = layoutGui(dialog, { context: { measureText } })

    expect(diagnostics).toMatchObject([
      { code: 'text-clipped', message: 'Text requires 54 × 16, available 25 × 25', file: 'gui/composition.gui', line: 7, box: { node: { name: 'clipped' } } },
      { code: 'text-elided', message: 'Text requires 54 × 16, available 25 × 25', file: 'gui/composition.gui', line: 7, box: { node: { name: 'elided' } } },
    ])
  })
})

describe('Vic3 canvas picking', () => {
  it('moves and clips hit rectangles when an oversized scrollwidget is scrolled', () => {
    const row = widget('button', 'off-screen action', { position: vector(10, 60), size: vector(36, 30) })
    const viewport = widget('scrollarea', 'viewport', { position: vector(15, 10), size: vector(80, 50) }, [
      widget('scrollwidget', 'contents', {}, [row]),
    ])
    const tree = widget('window', 'main', { size: vector(140, 120) }, [viewport])
    const { canvas, context, textures } = canvasFixture()
    const scene = { ...layoutGui(tree, { context, textures }), textures }
    const [, scroll, content] = scene.boxes
    expect(geometry(content)).toEqual([15, 10, 80, 90])
    expect(scroll.scrollMax).toBe(40)
    expect(paintGui(canvas, scene).hits.find(hit => hit.box.node === row)).toBeUndefined()

    const { hits } = paintGui(canvas, scene, new Map([[scroll, 30]]))

    expect(pick(hits, 30, 45)).toMatchObject({ box: { node: row }, x: 25, y: 40, w: 36, h: 20 })
    expect(pick(hits, 30, 45).scroller).toBe(scroll)
    expect(pick(hits, 30, 65).box.node.name).toBe('main')
    expect(pick(hits, -1, 45)).toBeUndefined()
    expect(context.rect).toHaveBeenCalledWith(15, 10, 80, 50)
    expect(context.translate).toHaveBeenCalledWith(0, -30)
  })

  it('uses the later control for equal rectangles and ignores fully transparent controls', () => {
    const bounds = { position: vector(10, 10), size: vector(30, 20) }
    const tree = widget('window', 'main', { size: vector(100, 80) }, [
      widget('icon', 'base', bounds), widget('icon', 'front', bounds),
      widget('icon', 'transparent', { ...bounds, alpha: '0' }),
    ])
    const { canvas, context, textures } = canvasFixture()
    const { hits } = paintGui(canvas, { ...layoutGui(tree, { context, textures }), textures })

    expect(hits.map(hit => hit.box.node.name)).toEqual(['main', 'base', 'front'])
    expect(pick(hits, 12, 12).box.node.name).toBe('front')
    expect(pick(hits, 45, 15).box.node.name).toBe('main')
  })
})
