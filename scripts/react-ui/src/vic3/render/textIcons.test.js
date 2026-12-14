import { describe, expect, it, vi } from 'vitest'
import { compileGui } from '../compiler/index.js'
import { drawText, prepareText } from './text.js'
import { attachTextIcons, createTextIconIndex } from './textIcons.js'

const game = `
  @small = 10
  texticon = { icon = symbol iconsize = { texture = "gfx/small.dds" fontsize = @small } }
  texticon = { icon = symbol iconsize = { texture = "gfx/large.dds" fontsize = 20 } }
  textbox = { name = Panel raw_text = "Sample" }
`
const mod = `
  texticon = { icon = symbol iconsize = { texture = "gfx/custom.dds" fontsize = 20 size = { 30 20 } } }
  texticon = { icon = number_one iconsize = { texture = "gfx/number.dds" fontsize = 20 size = { 20 20 } } }
`
const gui = compileGui([{ path: 'gui/texticons.gui', text: game }, { path: 'gui/mod.gui', text: mod }])
const index = createTextIconIndex(gui)
const paths = nodes => nodes.map(node => node.props.texture)

function canvas() {
  return {
    measureText: text => ({ width: [...text].length * 4 }),
    save: vi.fn(), restore: vi.fn(), beginPath: vi.fn(), rect: vi.fn(), clip: vi.fn(), fillText: vi.fn(),
  }
}

function box(node, text, w = 100, h = text.height) {
  return { node, text, x: 0, y: 0, w, h, inset: { top: 0, bottom: 0, left: 0, right: 0 } }
}

describe('Vic3 inline text icons', () => {
  it('preloads referenced font variants once and includes extra example texts', () => {
    const node = { text: '@Symbol! @undefined!', props: {}, children: [{ text: '@symbol!' }] }
    const extras = attachTextIcons(node, index, { extraTexts: ['@number_one!', '@Symbol!'] })

    expect(paths(extras)).toEqual(['gfx/small.dds', 'gfx/custom.dds', 'gfx/number.dds'])
    expect([...node.textIcons.keys()]).toEqual(['symbol'])
    expect([...node.children[0].textIcons.keys()]).toEqual(['symbol'])
  })

  it('measures native dimensions, wraps an icon atomically and paints it with neighboring text', () => {
    const ctx = canvas()
    const textures = { size: () => ({ width: 20, height: 10 }), draw: vi.fn(() => true) }
    const node = { text: 'Hi@symbol!\nB', props: { fontsize: '10', multiline: 'yes' } }
    const [image] = attachTextIcons(node, index, { textures })
    const layout = prepareText(ctx, node, 'serif', 20)

    expect(layout.lines.map(line => line.width)).toEqual([8, 20, 4])
    drawText(ctx, box(node, layout, 20), textures)

    expect(textures.draw).toHaveBeenCalledExactlyOnceWith(ctx, image, 0, 16, 20, 10)
    expect(ctx.fillText.mock.calls).toEqual([['Hi', 0, 7], ['B', 0, 35]])
  })

  it('scales explicit icon size with a fitted label and keeps icons whole when eliding', () => {
    const ctx = canvas()
    const node = { text: 'A@symbol!B', props: { fontsize: '20', fontsize_min: '10', elide: 'right' } }
    attachTextIcons(node, index)
    expect(prepareText(ctx, node, 'serif', 100)).toMatchObject({ size: 20, width: 38 })
    expect(prepareText(ctx, node, 'serif', 15)).toMatchObject({ size: 10, width: 18 })

    const layout = prepareText(ctx, node, 'serif', 100)
    const textures = { draw: vi.fn(() => true) }
    drawText(ctx, box(node, layout, 10), textures)
    expect(textures.draw).not.toHaveBeenCalled()
    expect(ctx.fillText.mock.calls).toEqual([['A', 0, 14], ['…', 4, 14]])
  })

  it('reattaches icons after sample substitution and keeps unknown or missing textures readable', () => {
    const ctx = canvas()
    const node = { text: '@symbol!', props: { fontsize: '20' } }
    attachTextIcons(node, index)
    node.text = '@number_one! @missing!'
    const textures = { size: () => ({ width: 32, height: 32 }), draw: vi.fn(() => true) }
    attachTextIcons(node, index, { textures })
    const layout = prepareText(ctx, node, 'serif', 100)
    drawText(ctx, box(node, layout), textures)

    expect([...node.textIcons.keys()]).toEqual(['number_one'])
    expect(textures.draw.mock.calls[0].slice(2)).toEqual([0, 3.5, 20, 20])
    expect(ctx.fillText).toHaveBeenCalledExactlyOnceWith(' @missing!', 20, 14)

    attachTextIcons(node, index, { textures: { size: () => null } })
    expect(node.textIcons).toBeUndefined()
    expect(prepareText(ctx, node, 'serif', 100).lines[0].runs[0].text).toBe(node.text)
  })
})
