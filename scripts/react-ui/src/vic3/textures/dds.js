import { decodeBc7 } from './bc7.js'

export const MAX_TEXTURE_PIXELS = 16 * 1024 * 1024
const MAX_TEXTURE_SIDE = 8192
const DDS_MAGIC = 0x20534444
const RGB_MASKS = {
  rgba: [0x000000ff, 0x0000ff00, 0x00ff0000, 0xff000000],
  bgra: [0x00ff0000, 0x0000ff00, 0x000000ff, 0xff000000],
  bgrx: [0x00ff0000, 0x0000ff00, 0x000000ff, 0],
}
const DXGI_FORMATS = new Map([
  [27, 'rgba'], [28, 'rgba'], [29, 'rgba'],
  [70, 'bc1'], [71, 'bc1'], [72, 'bc1'],
  [73, 'bc2'], [74, 'bc2'], [75, 'bc2'],
  [76, 'bc3'], [77, 'bc3'], [78, 'bc3'],
  [79, 'bc4'], [80, 'bc4'], [82, 'bc5'], [83, 'bc5'],
  [87, 'bgra'], [88, 'bgrx'], [90, 'bgra'], [91, 'bgra'], [92, 'bgrx'], [93, 'bgrx'],
  [97, 'bc7'], [98, 'bc7'], [99, 'bc7'],
])
const FOUR_CC_FORMATS = new Map([
  ['DXT1', 'bc1'], ['DXT2', 'bc2'], ['DXT3', 'bc2'], ['DXT4', 'bc3'], ['DXT5', 'bc3'],
  ['ATI1', 'bc4'], ['BC4U', 'bc4'], ['ATI2', 'bc5'], ['BC5U', 'bc5'],
])

export function assertTextureDimensions(width, height) {
  if (!width || !height || width > MAX_TEXTURE_SIDE || height > MAX_TEXTURE_SIDE || width * height > MAX_TEXTURE_PIXELS) {
    throw new Error(`Texture dimensions exceed preview limits (${width} × ${height}).`)
  }
}

function readDdsFormat(header) {
  const pixelFlags = header.getUint32(80, true)
  if (pixelFlags & 0x04) {
    const fourCC = String.fromCharCode(...new Uint8Array(header.buffer, 84, 4))
    if (fourCC === 'DX10') {
      if (header.byteLength < 148) throw new Error('Truncated DDS DX10 header.')
      if (header.getUint32(132, true) !== 3 || header.getUint32(136, true) & 4 || header.getUint32(140, true) !== 1) {
        throw new Error('Only single, two-dimensional DDS surfaces are supported.')
      }
      const dxgi = header.getUint32(128, true)
      const encoding = DXGI_FORMATS.get(dxgi)
      if (!encoding) throw new Error(`Unsupported DDS DXGI format ${dxgi}.`)
      return { encoding, offset: 148, alphaMode: header.getUint32(144, true) & 7 }
    }
    const encoding = FOUR_CC_FORMATS.get(fourCC)
    if (!encoding) throw new Error(`Unsupported DDS FourCC ${JSON.stringify(fourCC)}.`)
    return { encoding, offset: 128, alphaMode: fourCC === 'DXT2' || fourCC === 'DXT4' ? 2 : 0 }
  }

  const bits = header.getUint32(88, true)
  if (!(pixelFlags & 0x40) || ![24, 32].includes(bits)) throw new Error(`Unsupported DDS pixel format (${bits} bits).`)
  const masks = [92, 96, 100, 104].map((offset) => header.getUint32(offset, true))
  if (!(pixelFlags & 1)) masks[3] = 0
  return { encoding: 'rgb', offset: 128, bytesPerPixel: bits / 8, masks }
}

export function inspectDds(buffer, fileSize = buffer.byteLength) {
  const header = new DataView(buffer)
  if (header.byteLength < 128 || header.getUint32(0, true) !== DDS_MAGIC ||
      header.getUint32(4, true) !== 124 || header.getUint32(76, true) !== 32) {
    throw new Error('Invalid or truncated DDS header.')
  }
  if (header.getUint32(112, true) & 0x20fe00 || header.getUint32(24, true) > 1) {
    throw new Error('Only single, two-dimensional DDS surfaces are supported.')
  }
  const height = header.getUint32(12, true)
  const width = header.getUint32(16, true)
  assertTextureDimensions(width, height)

  const format = readDdsFormat(header)
  const masks = format.masks ?? RGB_MASKS[format.encoding]
  if (masks) {
    const bytesPerPixel = format.bytesPerPixel ?? 4
    const pitch = header.getUint32(8, true) & 0x08 ? header.getUint32(20, true) : width * bytesPerPixel
    const dataEnd = format.offset + pitch * height
    if (pitch < width * bytesPerPixel || dataEnd > fileSize) {
      throw new Error('Invalid or truncated DDS pixel data.')
    }
    return { ...format, width, height, masks, bytesPerPixel, pitch, dataEnd }
  }

  const blockBytes = format.encoding === 'bc1' || format.encoding === 'bc4' ? 8 : 16
  const dataEnd = format.offset + Math.ceil(width / 4) * Math.ceil(height / 4) * blockBytes
  if (dataEnd > fileSize) throw new Error('Truncated DDS block data.')
  return { ...format, width, height, blockBytes, dataEnd }
}

function channelReader(mask, fallback, bits) {
  if (!mask) return () => fallback
  const shift = 31 - Math.clz32(mask & -mask)
  const maximum = mask >>> shift
  if ((maximum & (maximum + 1)) !== 0 || (bits === 24 && mask > 0xffffff)) {
    throw new Error('Unsupported DDS channel mask.')
  }
  if (maximum === 255) return (pixel) => (pixel & mask) >>> shift
  return (pixel) => ((pixel & mask) >>> shift) * 255 / maximum
}

function unpackRgb(view, rgba, format) {
  const { width, height, offset, pitch, bytesPerPixel, masks, alphaMode } = format
  const [red, green, blue, alpha] = masks.map((mask, index) => channelReader(mask, index === 3 ? 255 : 0, bytesPerPixel * 8))
  const readPixel = bytesPerPixel === 4
    ? (position) => view.getUint32(position, true)
    : (position) => view.getUint16(position, true) | view.getUint8(position + 2) << 16
  let output = 0
  for (let row = 0; row < height; row += 1) {
    const start = offset + row * pitch
    for (let column = 0; column < width; column += 1) {
      const pixel = readPixel(start + column * bytesPerPixel)
      rgba[output] = red(pixel)
      rgba[output + 1] = green(pixel)
      rgba[output + 2] = blue(pixel)
      rgba[output + 3] = alphaMode === 3 ? 255 : alpha(pixel)
      output += 4
    }
  }
}

function writeRgb565(palette, index, pixel) {
  const red = pixel >>> 11
  const green = (pixel >>> 5) & 63
  const blue = pixel & 31
  palette[index] = (red << 3) | (red >>> 2)
  palette[index + 1] = (green << 2) | (green >>> 4)
  palette[index + 2] = (blue << 3) | (blue >>> 2)
  palette[index + 3] = 255
}

function unpackBcColors(view, offset, palette, useBc1Alpha) {
  const first = view.getUint16(offset, true)
  const second = view.getUint16(offset + 2, true)
  writeRgb565(palette, 0, first)
  writeRgb565(palette, 4, second)
  const shortPalette = useBc1Alpha && first <= second
  for (let channel = 0; channel < 3; channel += 1) {
    const left = palette[channel]
    const right = palette[channel + 4]
    palette[channel + 8] = shortPalette ? (left + right) / 2 : (2 * left + right) / 3
    palette[channel + 12] = shortPalette ? 0 : (left + 2 * right) / 3
  }
  palette[11] = 255
  palette[15] = shortPalette ? 0 : 255
}

function unpackBcChannel(view, offset, channel) {
  const low = view.getUint8(offset)
  const high = view.getUint8(offset + 1)
  const steps = low > high ? 7 : 5
  const indices = view.getUint32(offset + 2, true) + view.getUint16(offset + 6, true) * 2 ** 32
  for (let pixel = 0, selectors = indices; pixel < 16; pixel += 1, selectors = Math.floor(selectors / 8)) {
    const index = selectors % 8
    if (index === 0) channel[pixel] = low
    else if (index === 1) channel[pixel] = high
    else if (index - 1 < steps) channel[pixel] = ((steps - index + 1) * low + (index - 1) * high) / steps
    else channel[pixel] = index === 6 ? 0 : 255
  }
}

function unpackColorBlock(view, offset, encoding, palette, alpha) {
  if (encoding === 'bc2') {
    for (let pixel = 0; pixel < 16; pixel += 1) {
      const nibble = (view.getUint8(offset + (pixel >>> 1)) >>> ((pixel & 1) * 4)) & 15
      alpha[pixel] = nibble * 17
    }
  } else if (encoding === 'bc3') {
    unpackBcChannel(view, offset, alpha)
  }
  const colorOffset = offset + (encoding === 'bc1' ? 0 : 8)
  unpackBcColors(view, colorOffset, palette, encoding === 'bc1')
  return view.getUint32(colorOffset + 4, true)
}

function decodeBlocks(view, rgba, format) {
  const { width, height, encoding, alphaMode, blockBytes } = format
  const palette = new Uint8Array(16)
  const channelA = new Uint8Array(16)
  const channelB = new Uint8Array(16)
  const colorBlock = encoding !== 'bc4' && encoding !== 'bc5'
  let offset = format.offset
  for (let blockY = 0; blockY < height; blockY += 4) {
    for (let blockX = 0; blockX < width; blockX += 4) {
      let selectors = 0
      if (colorBlock) {
        selectors = unpackColorBlock(view, offset, encoding, palette, channelA)
      } else {
        unpackBcChannel(view, offset, channelA)
        if (encoding === 'bc5') unpackBcChannel(view, offset + 8, channelB)
      }
      offset += blockBytes
      for (let y = 0; y < Math.min(4, height - blockY); y += 1) {
        for (let x = 0; x < Math.min(4, width - blockX); x += 1) {
          const pixel = x + y * 4
          const output = ((blockY + y) * width + blockX + x) * 4
          if (colorBlock) {
            const entry = ((selectors >>> (pixel * 2)) & 3) * 4
            rgba[output] = palette[entry]
            rgba[output + 1] = palette[entry + 1]
            rgba[output + 2] = palette[entry + 2]
            rgba[output + 3] = alphaMode === 3 ? 255 : (encoding === 'bc1' ? palette[entry + 3] : channelA[pixel])
          } else {
            rgba[output] = channelA[pixel]
            rgba[output + 1] = channelB[pixel]
            rgba[output + 3] = 255
          }
        }
      }
    }
  }
}

function restoreStraightAlpha(data) {
  for (let pixel = 0; pixel < data.length; pixel += 4) {
    const alpha = data[pixel + 3]
    if (alpha === 255) continue
    const scale = alpha ? 255 / alpha : 0
    data[pixel] *= scale
    data[pixel + 1] *= scale
    data[pixel + 2] *= scale
  }
}

export function decodeDds(buffer) {
  const format = inspectDds(buffer)
  const { width, height, masks, alphaMode } = format
  const rgba = new Uint8ClampedArray(width * height * 4)
  const view = new DataView(buffer)
  if (masks) unpackRgb(view, rgba, format)
  else if (format.encoding === 'bc7') decodeBc7(view, rgba, format)
  else decodeBlocks(view, rgba, format)
  if (alphaMode === 2) restoreStraightAlpha(rgba)
  return { width, height, data: rgba }
}
