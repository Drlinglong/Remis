import { assertTextureDimensions, decodeDds, inspectDds } from './dds.js'

const MAX_DDS_BYTES = 96 * 1024 * 1024
const MAX_RASTER_BYTES = 32 * 1024 * 1024
const JPEG_HEADER_BYTES = 1024 * 1024
const JPEG_SIZE_MARKERS = new Set([0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf])

export function createSurface() {
  if (typeof OffscreenCanvas === 'function') return new OffscreenCanvas(1, 1)
  return document.createElement('canvas')
}

export function releaseSurface(surface) {
  if (surface.close) {
    surface.close()
  } else {
    surface.width = 0
    surface.height = 0
  }
}

function readPngSize(view) {
  if (view.byteLength < 24 || view.getUint32(0) !== 0x89504e47 || view.getUint32(4) !== 0x0d0a1a0a ||
      view.getUint32(8) !== 13 || view.getUint32(12) !== 0x49484452) {
    throw new Error('Invalid PNG header.')
  }
  return { width: view.getUint32(16), height: view.getUint32(20) }
}

function readJpegSize(view) {
  if (view.byteLength < 4 || view.getUint16(0) !== 0xffd8) throw new Error('Invalid JPEG header.')
  let position = 2
  while (position + 4 < view.byteLength && view.getUint8(position) === 0xff) {
    position += 1
    while (position < view.byteLength && view.getUint8(position) === 0xff) position += 1
    if (position + 3 > view.byteLength) break
    const marker = view.getUint8(position)
    if (marker === 0xda || marker === 0xd9) break
    const segmentSize = view.getUint16(position + 1)
    if (segmentSize < 2 || position + 1 + segmentSize > view.byteLength) break
    if (segmentSize >= 8 && JPEG_SIZE_MARKERS.has(marker)) {
      return { width: view.getUint16(position + 6), height: view.getUint16(position + 4) }
    }
    position += 1 + segmentSize
  }
  throw new Error('JPEG dimensions could not be read within the preview header limit.')
}

function uint24(view, offset) {
  return view.getUint8(offset) | (view.getUint8(offset + 1) << 8) | (view.getUint8(offset + 2) << 16)
}

function readWebpSize(view) {
  if (view.byteLength < 25 || view.getUint32(0) !== 0x52494646 || view.getUint32(8) !== 0x57454250) {
    throw new Error('Invalid WebP header.')
  }
  const chunk = view.getUint32(12)
  const chunkSize = view.getUint32(16, true)
  if (chunk === 0x56503858 && chunkSize >= 10 && view.byteLength >= 30) {
    return { width: uint24(view, 24) + 1, height: uint24(view, 27) + 1 }
  }
  if (chunk === 0x56503820 && chunkSize >= 10 && view.byteLength >= 30 && uint24(view, 23) === 0x2a019d) {
    return { width: view.getUint16(26, true) & 0x3fff, height: view.getUint16(28, true) & 0x3fff }
  }
  if (chunk === 0x5650384c && chunkSize >= 5 && view.getUint8(20) === 0x2f) {
    const dimensions = view.getUint32(21, true)
    return { width: (dimensions & 0x3fff) + 1, height: ((dimensions >>> 14) & 0x3fff) + 1 }
  }
  throw new Error('Unsupported or truncated WebP header.')
}

const RASTER_FORMATS = {
  png: ['image/png', 24, readPngSize],
  jpg: ['image/jpeg', JPEG_HEADER_BYTES, readJpegSize],
  jpeg: ['image/jpeg', JPEG_HEADER_BYTES, readJpegSize],
  webp: ['image/webp', 30, readWebpSize],
}

function assertCacheSpace(width, height, availablePixels) {
  assertTextureDimensions(width, height)
  if (width * height > availablePixels) throw new Error('Decoded texture cache limit reached for this preview.')
}

export async function loadTextureImage(file, extension, availablePixels) {
  const byteLimit = extension === 'dds' ? MAX_DDS_BYTES : MAX_RASTER_BYTES
  if (file.size > byteLimit) throw new Error('Texture file exceeds the preview size limit.')

  if (extension === 'dds') {
    const header = await file.slice(0, 148).arrayBuffer()
    const { width, height, dataEnd } = inspectDds(header, file.size)
    assertCacheSpace(width, height, availablePixels)
    const { data } = decodeDds(await file.slice(0, dataEnd).arrayBuffer())
    const surface = createSurface()
    surface.width = width
    surface.height = height
    try {
      const context = surface.getContext('2d')
      if (!context) throw new Error('Canvas 2D is unavailable.')
      context.putImageData(new ImageData(data, width, height), 0, 0)
    } catch (error) {
      releaseSurface(surface)
      throw error
    }
    return surface
  }

  const [mime, headerBytes, readSize] = RASTER_FORMATS[extension]
  const header = new DataView(await file.slice(0, headerBytes).arrayBuffer())
  const { width, height } = readSize(header)
  assertCacheSpace(width, height, availablePixels)
  const bitmap = await createImageBitmap(file.slice(0, file.size, mime))
  try {
    assertCacheSpace(bitmap.width, bitmap.height, availablePixels)
  } catch (error) {
    bitmap.close()
    throw error
  }
  return bitmap
}
