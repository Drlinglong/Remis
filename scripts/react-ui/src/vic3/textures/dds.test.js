import { describe, expect, it } from 'vitest'
import { decodeDds, inspectDds } from './dds.js'

function dds({ width = 4, height = 4, fourCC, dxgi, masks, pitch = width * 4, payload, alphaMode = 0 }) {
  const offset = dxgi ? 148 : 128
  const buffer = new ArrayBuffer(offset + payload.length)
  const view = new DataView(buffer)
  view.setUint32(0, 0x20534444, true)
  view.setUint32(4, 124, true)
  view.setUint32(8, fourCC || dxgi ? 0x81007 : 0x100f, true)
  view.setUint32(12, height, true)
  view.setUint32(16, width, true)
  view.setUint32(20, pitch, true)
  view.setUint32(76, 32, true)
  view.setUint32(80, fourCC || dxgi ? 4 : 0x41, true)
  if (fourCC || dxgi) {
    new Uint8Array(buffer, 84, 4).set(Array.from(dxgi ? 'DX10' : fourCC, (character) => character.charCodeAt(0)))
  } else {
    view.setUint32(88, 32, true)
    const channels = masks ?? [0xff0000, 0xff00, 0xff, 0xff000000]
    channels.forEach((mask, index) => view.setUint32(92 + index * 4, mask, true))
  }
  if (dxgi) {
    view.setUint32(128, dxgi, true)
    view.setUint32(132, 3, true)
    view.setUint32(140, 1, true)
    view.setUint32(144, alphaMode, true)
  }
  new Uint8Array(buffer, offset).set(payload)
  return buffer
}

function pixel(data, index) {
  return Array.from(data.slice(index * 4, index * 4 + 4))
}

function hexBytes(value) {
  return Array.from(value.match(/[0-9a-f]{2}/g), (byte) => Number.parseInt(byte, 16))
}

// Synthetic BC7 blocks with reference RGBA rows from Pillow 12.0.
const BC7_CASES = [
  ['0', '3b6e6151a8ab609210b3ad2ff7ee0fec', [
    '252d46ff3b7f79ff8c089cff981d95ff', '4d376eff71a666ff921299ffa4338eff',
    '734294ff216d83ff8c089cffa4338eff', '182939ff549270ff981d95ffa4338eff',
  ]],
  ['1', '4e3e79b250afa3a1524ea779872d6b89', [
    'ec5b7affa5d782ffa7cd78ffabc16dff', '93f72affa2de37ffa2e18dffabc16dff',
    'b0c444ffb0c444ffbfab51ffadb763ff', 'a2de37ffde756dffde756dffbfab51ff',
  ]],
  ['2', 'ac51461ab91d7be08baea29809202900', [
    '70c38cff42dea5ff42dea5ff42e763ff', '42ef29ffa55445ff42ef29ff52b953ff',
    '42ef29ff73a336ff73a336ff42e763ff', '42dea5ff42dea5ff42dea5ff42e763ff',
  ]],
  ['3', 'd8fb450ff8c666ae9e8b3ef3690dae33', [
    'fd37cfffc149b9ff5ec297ff5ec297ff', 'c149b9ff456d8bff1fcd7dff1fcd7dff',
    'a1b5b2ffe0aaccffa1b5b2ffa1b5b2ff', '456d8bfffd37cfff456d8bfffd37cfff',
  ]],
  ['4 with swapped indices', 'd0481865ac756c92177dbd040eb60d2a', [
    '3445563a1045b552341c563a3459563a', '4245313125307d442d59693f421c3131',
    '171ca24d1730a24d1759a24d1730a24d', '42303131251c7d44341c563a3b304436',
  ]],
  ['4 with primary color indices', '300f800d2b45be46ae28879e41b1060c', [
    '6c49915351dead006349915392499153', '5adead006c00847b5195a0286300847b',
    '5adead0089499153634991536c499153', '5100847b514991536c4991535195a028',
  ]],
  ['5', 'e01f82299a276698213e909fdb0be725', [
    '3e4c32f33e4c4df32c6932d03e4c66f3', '08a3668908a34d892c6919d03e4c19f3',
    '3e4c66f31a8632ac3e4c4df308a36689', '08a3328908a332893e4c4df308a31989',
  ]],
  ['6', 'c04db891c7dfbb87e1282d1520391bf2', [
    '371bf1bbbae6ef1a818ef0604b39f1a3', 'afd5ef274b39f1a36562f0834029f1b0',
    '371bf1bb4b39f1a38a9bf0555347f198', '9ebaf03d4029f1b04b39f1a3c3f3ef0f',
  ]],
  ['7', '802b73624ae614ad8a0e7d9d80bd261b', [
    '6192a2186192a218107151ba6d5c8789', '3d676ca27565aed79a51a2716d5c8789',
    '6d5c87893d676ca26e74aa98107151ba', '9a51a2716d5c87896883a6576192a218',
  ]],
]

describe('DDS preview decoding', () => {
  it('reads BGRA masks and padded row pitch without consuming mipmaps', () => {
    const buffer = dds({ width: 1, height: 2, pitch: 8, payload: [30, 20, 10, 128, 0, 0, 0, 0, 40, 50, 60, 255, 0, 0, 0, 0, 222] })
    const { width, height, data } = decodeDds(buffer)
    expect([width, height]).toEqual([1, 2])
    expect([...data]).toEqual([10, 20, 30, 128, 60, 50, 40, 255])
  })

  it('reads RGBA masks and DX10 RGBA8', () => {
    const payload = [20, 40, 60, 80]
    const raw = dds({ width: 1, height: 1, payload, masks: [0xff, 0xff00, 0xff0000, 0xff000000] })
    const dx10 = dds({ width: 1, height: 1, payload, dxgi: 29 })
    expect([...decodeDds(raw).data]).toEqual(payload)
    expect([...decodeDds(dx10).data]).toEqual(payload)
  })

  it('expands DXT1 transparency and clips partial blocks', () => {
    const block = [0x1f, 0, 0, 0xf8, 0xe4, 0xe4, 0xe4, 0xe4]
    const decoded = decodeDds(dds({ width: 4, height: 1, fourCC: 'DXT1', payload: block }))
    expect(pixel(decoded.data, 0)).toEqual([0, 0, 255, 255])
    expect(pixel(decoded.data, 1)).toEqual([255, 0, 0, 255])
    expect(pixel(decoded.data, 2)).toEqual([127, 0, 127, 255])
    expect(pixel(decoded.data, 3)).toEqual([0, 0, 0, 0])
    expect(decoded.data).toHaveLength(16)
  })

  it('uses DXT3 alpha nibbles and four RGB colors', () => {
    const decoded = decodeDds(dds({ fourCC: 'DXT3', payload: [0xf2, 0x81, 0, 0, 0, 0, 0, 0, 0x1f, 0, 0, 0xf8, 0xe4, 0, 0, 0] }))
    expect(pixel(decoded.data, 0)).toEqual([0, 0, 255, 34])
    expect(pixel(decoded.data, 1)).toEqual([255, 0, 0, 255])
    expect(pixel(decoded.data, 2)).toEqual([85, 0, 170, 17])
    expect(pixel(decoded.data, 3)).toEqual([170, 0, 85, 136])
  })

  it('uses both DXT5 alpha interpolation modes and the 48-bit selectors', () => {
    const block = [10, 110, 0x3a, 0, 0, 0, 0, 0xe0, 0xe0, 0x07, 0, 0, 0, 0, 0, 0]
    const low = decodeDds(dds({ fourCC: 'DXT5', payload: block })).data
    expect(pixel(low, 0)).toEqual([0, 255, 0, 30])
    expect(pixel(low, 1)).toEqual([0, 255, 0, 255])
    expect(pixel(low, 15)).toEqual([0, 255, 0, 255])
    block[0] = 110
    block[1] = 10
    const high = decodeDds(dds({ dxgi: 78, payload: block })).data
    expect(pixel(high, 0)).toEqual([0, 255, 0, 95])
    expect(pixel(high, 1)).toEqual([0, 255, 0, 24])
    expect(pixel(high, 15)).toEqual([0, 255, 0, 24])
  })

  it('decodes DX10 BC4 and BC5 as unsigned red and red/green channels', () => {
    const red = [100, 0, 0, 0, 0, 0, 0, 0]
    const green = [200, 0, 0, 0, 0, 0, 0, 0]
    expect(pixel(decodeDds(dds({ dxgi: 80, payload: red })).data, 0)).toEqual([100, 0, 0, 255])
    expect(pixel(decodeDds(dds({ dxgi: 83, payload: [...red, ...green] })).data, 0)).toEqual([100, 200, 0, 255])
  })

  it.each(BC7_CASES)('decodes reference BC7 mode %s', (_mode, compressed, expectedRows) => {
    const { data } = decodeDds(dds({ dxgi: 98, payload: hexBytes(compressed) }))
    expect([...data]).toEqual(hexBytes(expectedRows.join('')))
  })

  it.each([97, 98, 99])('clips partial DXGI %i blocks and reads only the top mipmap', (dxgi) => {
    const first = hexBytes('40100002400080000000000000000000')
    const second = hexBytes('40200002400080000000000000000000')
    const reserved = [0, ...Array(15).fill(0xa5)]
    const payload = [...first, ...second, ...reserved, ...first, 0xff]
    const buffer = dds({ width: 5, height: 5, dxgi, payload })
    const { width, height, data } = decodeDds(buffer)
    expect([width, height]).toEqual([5, 5])
    expect(data).toBeInstanceOf(Uint8ClampedArray)
    expect(data).toHaveLength(100)
    expect(pixel(data, 0)).toEqual([64, 32, 16, 128])
    expect(pixel(data, 19)).toEqual([128, 32, 16, 128])
    expect(pixel(data, 20)).toEqual([0, 0, 0, 0])
    expect(pixel(data, 24)).toEqual([64, 32, 16, 128])
    expect(inspectDds(buffer.slice(0, 148), buffer.byteLength).dataEnd).toBe(212)
  })

  it('applies the DDS alpha mode after decoding BC7 texels', () => {
    const payload = hexBytes('40100002400080000000000000000000')
    expect(pixel(decodeDds(dds({ dxgi: 98, payload, alphaMode: 2 })).data, 0)).toEqual([128, 64, 32, 128])
    expect(pixel(decodeDds(dds({ dxgi: 98, payload, alphaMode: 3 })).data, 0)).toEqual([64, 32, 16, 255])
  })

  it('rejects truncated, oversized, cube, array, and unsupported inputs', () => {
    expect(() => inspectDds(new ArrayBuffer(8))).toThrow('DDS header')
    expect(() => decodeDds(dds({ width: 8193, payload: [] }))).toThrow('dimensions')
    expect(() => decodeDds(dds({ payload: [] }))).toThrow('truncated DDS pixel data')
    expect(() => decodeDds(dds({ fourCC: 'DXT1', payload: [] }))).toThrow('Truncated DDS block data')
    expect(() => decodeDds(dds({ dxgi: 98, payload: Array(15).fill(0) }))).toThrow('Truncated DDS block data')
    expect(() => decodeDds(dds({ dxgi: 95, payload: [] }))).toThrow('Unsupported DDS DXGI format 95')
    const array = dds({ dxgi: 28, payload: [] })
    new DataView(array).setUint32(140, 2, true)
    expect(() => decodeDds(array)).toThrow('two-dimensional')
    const cube = dds({ payload: [] })
    new DataView(cube).setUint32(112, 0x200, true)
    expect(() => decodeDds(cube)).toThrow('two-dimensional')
  })
})
