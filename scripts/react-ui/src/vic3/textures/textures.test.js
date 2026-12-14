import { Blob } from 'node:buffer'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { blendModeOf, blendPixels, createTexturePainter, textureLayers, tintPixels } from './composition.js'
import { loadTextureImage } from './images.js'
import { createTextureStore } from './index.js'
import { frameOf, spritePatches, spriteProperties } from './sprites.js'

const rgba = (...channels) => new Uint8ClampedArray(channels)
const neutral = [1, 1, 1, 1]

function widget(props = {}, children = [], kind = 'icon') {
  return { kind, type: kind, props, children, file: 'gui/eventwindow.gui', line: 23 }
}

function pngHeader(width, height) {
  const header = new ArrayBuffer(24)
  const view = new DataView(header)
  const fields = [0x89504e47, 0x0d0a1a0a, 13, 0x49484452, width, height]
  fields.forEach((value, index) => view.setUint32(index * 4, value))
  return new Blob([header])
}

function mockCompositionSurfaces() {
  const readPixels = vi.fn(() => ({ data: rgba(200, 100, 50, 255) }))
  class Surface {
    getContext() {
      return {
        save: vi.fn(), restore: vi.fn(), scale: vi.fn(), drawImage: vi.fn(),
        getImageData: readPixels, putImageData: vi.fn(),
      }
    }
  }
  vi.stubGlobal('OffscreenCanvas', Surface)
  const context = { getTransform: () => ({ a: 1, b: 0, c: 0, d: 1 }), drawImage: vi.fn() }
  return { context, readPixels }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('static Vic3 sprites', () => {
  it('selects the normal state frame on a two-dimensional atlas', () => {
    const atlas = { width: 240, height: 88 }
    const props = { framesize: ['80', '44'], upframe: '2' }
    const normal = widget({ name: '_show', frame: '5' }, [], 'state')
    const hovered = widget({ name: '_mouse_enter', frame: '3' }, [], 'state')
    const button = widget(props, [hovered, normal], 'button')
    expect(frameOf(atlas, spriteProperties(button))).toEqual({ x: 80, y: 44, width: 80, height: 44 })
    expect(frameOf(atlas, props)).toEqual({ x: 80, y: 0, width: 80, height: 44 })
    expect(frameOf(atlas, { ...props, frame: '20' })).toEqual({ x: 0, y: 0, width: 80, height: 44 })
  })

  it('uses four independent sprite borders and applies density only to destination and tile size', () => {
    const frame = { x: 80, y: 44, width: 80, height: 44 }
    const props = {
      spritetype: 'Corneredtiled', spriteborder: ['8', '12'], spriteborder_right: '20',
      spriteborder_bottom: '4', texture_density: '2',
    }
    const patches = spritePatches(frame, props, 200, 50)
    expect(patches).toHaveLength(9)
    expect(patches[0]).toEqual({ source: [80, 44, 8, 12], destination: [0, 0, 4, 6], tileX: 0, tileY: 0 })
    expect(patches[4]).toEqual({ source: [88, 56, 52, 28], destination: [4, 6, 186, 42], tileX: 26, tileY: 14 })
    expect(patches[8]).toEqual({ source: [140, 84, 20, 4], destination: [190, 48, 10, 2], tileX: 0, tileY: 0 })
    const stretched = spritePatches(frame, { ...props, spritetype: 'Corneredstretched' }, 200, 50)
    expect(stretched[4]).toEqual({ ...patches[4], tileX: 0, tileY: 0 })
  })

  it('clips oversized tiling cells and fits borders to undersized controls', () => {
    const frame = { x: 0, y: 0, width: 80, height: 44 }
    expect(spritePatches(frame, { spritetype: 'Corneredtiled' }, 10, 10)).toEqual([
      { source: [0, 0, 80, 44], destination: [0, 0, 10, 10], tileX: 80, tileY: 44 },
    ])
    const patches = spritePatches(frame, { spritetype: 'Corneredtiled', spriteborder: ['12', '20'] }, 8, 6)
    expect(patches.map(({ destination }) => destination)).toEqual([
      [0, 0, 4, 3], [4, 0, 4, 3], [0, 3, 4, 3], [4, 3, 4, 3],
    ])
  })
})

describe('texture layer pixels', () => {
  it('uses alpha alone for masks and interpolates mask strength', () => {
    const pixels = rgba(50, 80, 255, 255, 5, 20, 15, 255, 12, 16, 17, 200)
    const mask = rgba(255, 255, 255, 0, 0, 0, 0, 127, 0, 0, 0, 255)
    blendPixels(pixels, mask, blendModeOf({ blend_mode: 'mask' }), 0.5, neutral)
    expect([...pixels]).toEqual([50, 80, 255, 128, 5, 20, 15, 191, 12, 16, 17, 200])
  })

  it('applies named layer overrides from the static button state', () => {
    const overlay = widget({ name: 'velvet', texture: 'gfx/velvet.dds', alpha: '1' }, [], 'modify_texture')
    const hover = widget({ name: 'hover', texture: 'gfx/hover.dds', alpha: '1' }, [], 'modify_texture')
    const initial = widget({ name: '_show' }, [
      widget({ name: 'velvet', alpha: '0.75' }, [], 'modify_texture'),
      widget({ name: 'hover', alpha: '0' }, [], 'modify_texture'),
    ], 'state')
    expect(textureLayers(widget({}, [overlay, hover, initial], 'button'))).toEqual([
      { ...overlay, props: { ...overlay.props, alpha: '0.75' } },
    ])
  })

  it('shades a partially transparent sprite in order without closing its opening', () => {
    const pixels = rgba(100, 150, 50, 160, 0, 0, 0, 0)
    blendPixels(pixels, rgba(128, 0, 255, 255, 255, 255, 255, 255), 'multiply', 0.5, neutral)
    expect([...pixels]).toEqual([75, 75, 50, 160, 0, 0, 0, 0])
    blendPixels(pixels, rgba(255, 0, 128, 255, 255, 255, 255, 255), 'overlay', 0.5, neutral)
    expect([...pixels]).toEqual([112, 38, 50, 160, 0, 0, 0, 0])
    tintPixels(pixels, [0.5, 1, 0.25, 0.5])
    expect([...pixels]).toEqual([56, 38, 12, 80, 0, 0, 0, 0])
  })

  it('combines normal decorative textures with source-over alpha', () => {
    const pixels = rgba(255, 0, 0, 255, 0, 0, 0, 0)
    blendPixels(pixels, rgba(0, 0, 255, 128, 20, 40, 60, 255), blendModeOf({ blend_mode: 'blend' }), 1, neutral)
    expect([...pixels]).toEqual([127, 0, 128, 255, 20, 40, 60, 255])
  })
})

describe('local texture store', () => {
  it('deduplicates references and reads the density-adjusted frame size', async () => {
    const image = { width: 80, height: 50, close: vi.fn() }
    const decode = vi.fn().mockResolvedValue(image)
    vi.stubGlobal('createImageBitmap', decode)
    const readFile = vi.fn().mockResolvedValue(pngHeader(80, 50))
    const store = createTextureStore(readFile)
    const sprite = widget({ texture: 'gfx\\frame.png', framesize: ['40', '25'], texture_density: '2' })
    expect(await store.load([sprite, widget({ texture: 'gfx/frame.png' })])).toEqual([])
    expect(await store.load(sprite)).toEqual([])
    expect(readFile).toHaveBeenCalledOnce()
    expect(readFile).toHaveBeenCalledWith('gfx/frame.png')
    expect(decode.mock.calls[0][0].type).toBe('image/png')
    expect(store.size(sprite)).toEqual({ width: 20, height: 12.5 })

    const context = { save: vi.fn(), translate: vi.fn(), drawImage: vi.fn(), restore: vi.fn() }
    expect(store.draw(context, sprite, 3, 5, 100, 40)).toBe(true)
    expect(context.drawImage).toHaveBeenCalledWith(image, 0, 0, 40, 25, 0, 0, 100, 40)
    store.dispose()
    expect(image.close).toHaveBeenCalledOnce()
    expect(store.size(sprite)).toBeNull()
    expect(store.draw(context, sprite, 3, 5, 100, 40)).toBe(false)
  })

  it('rejects external paths, inactive states and layers, and unsupported image types', async () => {
    const readFile = vi.fn().mockResolvedValue(null)
    const root = widget({}, [
      widget({ texture: 'https://example.org/wall.png' }),
      widget({ texture: 'gfx/../wall.png' }),
      widget({ texture: 'gfx/bad.svg' }),
      widget({ texture: '[Event.GetTexture]' }),
      widget({ texture: 'gfx/missing.dds' }),
      widget({ texture: 'gfx/hover.png' }, [], 'state'),
      widget({ texture: 'gfx/hover-layer.png', alpha: '0' }, [], 'modify_texture'),
    ])
    const store = createTextureStore(readFile)
    const diagnostics = await store.load(root)
    expect(diagnostics.map(({ code }) => code)).toEqual(['texture-path', 'texture-format', 'texture-dynamic', 'texture-missing'])
    expect(diagnostics.every(({ file, line }) => file === 'gui/eventwindow.gui' && line === 23)).toBe(true)
    expect(readFile.mock.calls).toEqual([['gfx/missing.dds']])
  })

  it('rejects oversized or spoofed raster headers before invoking browser decode', async () => {
    vi.stubGlobal('createImageBitmap', vi.fn())
    await expect(loadTextureImage(pngHeader(50000, 50000), 'png', 100)).rejects.toThrow('dimensions')
    await expect(loadTextureImage(pngHeader(30, 30), 'png', 100)).rejects.toThrow('cache limit')
    await expect(loadTextureImage(new Blob(['<svg xmlns="http://www.w3.org/2000/svg"></svg>']), 'png', 100)).rejects.toThrow('Invalid PNG')
    expect(createImageBitmap).not.toHaveBeenCalled()
  })

  it('checks JPEG and WebP dimensions before decoding the selected Blob', async () => {
    const jpeg = new Blob([new Uint8Array([0xff, 0xd8, 0xff, 0xc0, 0, 8, 8, 0, 3, 0, 2, 1])])
    const webp = new Blob([new Uint8Array([82, 73, 70, 70, 17, 0, 0, 0, 87, 69, 66, 80,
      86, 80, 56, 76, 5, 0, 0, 0, 0x2f, 0x01, 0x80, 0, 0])])
    const decode = vi.fn().mockResolvedValue({ width: 2, height: 3 })
    vi.stubGlobal('createImageBitmap', decode)
    await loadTextureImage(jpeg, 'jpg', 6)
    await loadTextureImage(webp, 'webp', 6)
    expect(decode.mock.calls.map(([blob]) => blob.type)).toEqual(['image/jpeg', 'image/webp'])
  })

  it('reuses composited pixels across positions and visual tree copies until assets or layer properties change', async () => {
    const { context, readPixels } = mockCompositionSurfaces()
    vi.stubGlobal('createImageBitmap', vi.fn(async () => ({ width: 4, height: 4, close: vi.fn() })))
    const store = createTextureStore(async () => pngHeader(4, 4))
    const shading = widget({ texture: 'gfx/shading.png', blend_mode: 'overlay' }, [], 'modify_texture')
    const sprite = widget({ texture: 'gfx/frame.png' }, [shading])
    await store.load(sprite)
    expect(store.draw(context, sprite, 3, 5, 12, 18)).toBe(true)
    const [first] = context.drawImage.mock.calls[0]
    expect(readPixels).toHaveBeenCalledTimes(2)
    store.draw(context, structuredClone(sprite), 30, 50, 12, 18)
    expect(context.drawImage.mock.calls[1][0]).toBe(first)
    expect(readPixels).toHaveBeenCalledTimes(2)

    const modified = widget(sprite.props, [{ ...shading, props: { ...shading.props, alpha: '0.4' } }])
    store.draw(context, modified, 3, 5, 12, 18)
    expect(context.drawImage.mock.calls[2][0]).not.toBe(first)
    expect(readPixels).toHaveBeenCalledTimes(4)

    await store.load(widget({ texture: 'gfx/other.png' }))
    expect(first.width).toBe(0)
    await store.load(sprite)
    store.draw(context, sprite, 3, 5, 12, 18)
    const [reloaded] = context.drawImage.mock.calls[3]
    expect(reloaded).not.toBe(first)
    store.dispose()
    expect(reloaded.width).toBe(0)
  })

  it('evicts the least recently used composite when its pixel budget fills', () => {
    const { context } = mockCompositionSurfaces()
    const painter = createTexturePainter()
    const image = { width: 1, height: 1 }
    const paint = (line) => painter.draw(context, { ...widget({ color: ['0.5', '1', '1'] }), line }, image, () => null, 0, 0, 2048, 1024)
    for (const line of [1, 2, 3, 4, 1, 5]) paint(line)
    const [first] = context.drawImage.mock.calls[0]
    const [second] = context.drawImage.mock.calls[1]
    expect(context.drawImage.mock.calls[4][0]).toBe(first)
    expect(first.width).toBe(2048)
    expect(second.width).toBe(0)
    painter.dispose()
  })
})
