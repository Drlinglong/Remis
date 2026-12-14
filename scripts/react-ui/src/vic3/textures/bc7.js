import { PARTITION_ANCHORS, PARTITION_SUBSETS } from './bc7Partitions.js'

// Khronos Data Format, BC7 block layouts and interpolation.
// https://registry.khronos.org/DataFormat/specs/1.4/dataformat.1.4.html#bptc_bc7
const MODES = [
  { subsets: 3, partitionBits: 4, colorBits: 4, alphaBits: 0, pBitGroup: 1, indexBits: 3 },
  { subsets: 2, partitionBits: 6, colorBits: 6, alphaBits: 0, pBitGroup: 2, indexBits: 3 },
  { subsets: 3, partitionBits: 6, colorBits: 5, alphaBits: 0, pBitGroup: 0, indexBits: 2 },
  { subsets: 2, partitionBits: 6, colorBits: 7, alphaBits: 0, pBitGroup: 1, indexBits: 2 },
  { subsets: 1, partitionBits: 0, colorBits: 5, alphaBits: 6, pBitGroup: 0, indexBits: 2, secondIndexBits: 3 },
  { subsets: 1, partitionBits: 0, colorBits: 7, alphaBits: 8, pBitGroup: 0, indexBits: 2, secondIndexBits: 2 },
  { subsets: 1, partitionBits: 0, colorBits: 7, alphaBits: 7, pBitGroup: 1, indexBits: 4 },
  { subsets: 2, partitionBits: 6, colorBits: 5, alphaBits: 5, pBitGroup: 1, indexBits: 2 },
]
const WEIGHTS = {
  2: [0, 21, 43, 64],
  3: [0, 9, 18, 27, 37, 46, 55, 64],
  4: [0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64],
}

class BlockBitReader {
  constructor(view) {
    this.view = view
  }

  reset(offset) {
    this.offset = offset
    this.bits = 0
    this.available = 0
  }

  read(count) {
    if (this.available < count) {
      this.bits |= this.view.getUint8(this.offset) << this.available
      this.offset += 1
      this.available += 8
    }
    const value = this.bits & ((1 << count) - 1)
    this.bits >>>= count
    this.available -= count
    return value
  }
}

function readEndpoints(reader, endpoints, mode) {
  const { subsets, colorBits, alphaBits, pBitGroup } = mode
  const endpointCount = subsets * 2
  // Endpoints are stored channel-first, then in pairs ordered by subset.
  for (let channel = 0; channel < 4; channel += 1) {
    const bits = channel === 3 ? alphaBits : colorBits
    for (let endpoint = 0; endpoint < endpointCount; endpoint += 1) {
      endpoints[endpoint * 4 + channel] = bits ? reader.read(bits) : 255
    }
  }

  const hasPBit = pBitGroup !== 0
  const pBits = hasPBit ? reader.read(endpointCount / pBitGroup) : 0
  for (let endpoint = 0; endpoint < endpointCount; endpoint += 1) {
    const pBit = hasPBit ? (pBits >>> Math.floor(endpoint / pBitGroup)) & 1 : 0
    for (let channel = 0; channel < (alphaBits ? 4 : 3); channel += 1) {
      const bits = (channel === 3 ? alphaBits : colorBits) + Number(hasPBit)
      const position = endpoint * 4 + channel
      const highBits = ((endpoints[position] << Number(hasPBit)) | pBit) << (8 - bits)
      endpoints[position] = highBits | (highBits >>> bits)
    }
  }
}

function writeTexels(reader, block, endpoints, mode, partition, rotation, swapIndices, indices) {
  const { subsets, indexBits, secondIndexBits } = mode
  const subsetMap = PARTITION_SUBSETS[subsets][partition]
  const anchorMask = PARTITION_ANCHORS[subsets][partition]
  const weights = WEIGHTS[indexBits]
  const secondWeights = WEIGHTS[secondIndexBits]

  for (let texel = 0; texel < 16; texel += 1) {
    // The high index bit is omitted at each subset's anchor texel.
    indices[texel] = reader.read(indexBits - ((anchorMask >>> texel) & 1))
  }

  for (let texel = 0; texel < 16; texel += 1) {
    const firstWeight = weights[indices[texel]]
    const secondWeight = secondWeights ? secondWeights[reader.read(secondIndexBits - Number(texel === 0))] : firstWeight
    const colorWeight = swapIndices ? secondWeight : firstWeight
    const alphaWeight = swapIndices ? firstWeight : secondWeight
    const endpoint = ((subsetMap >>> (texel * 2)) & 3) * 8
    const output = texel * 4
    for (let channel = 0; channel < 4; channel += 1) {
      const weight = channel === 3 ? alphaWeight : colorWeight
      const first = endpoints[endpoint + channel]
      const second = endpoints[endpoint + channel + 4]
      block[output + channel] = ((64 - weight) * first + weight * second + 32) >>> 6
    }
    if (rotation) {
      const color = output + rotation - 1
      const alpha = block[output + 3]
      block[output + 3] = block[color]
      block[color] = alpha
    }
  }
}

function readBlock(reader, offset, block, endpoints, indices) {
  reader.reset(offset)
  const firstByte = reader.view.getUint8(offset)
  if (!firstByte) {
    block.fill(0)
    return
  }

  const modeNumber = 31 - Math.clz32(firstByte & -firstByte)
  const mode = MODES[modeNumber]
  reader.read(modeNumber + 1)
  const partition = reader.read(mode.partitionBits)
  const rotation = mode.secondIndexBits ? reader.read(2) : 0
  const swapIndices = modeNumber === 4 && reader.read(1) === 1
  readEndpoints(reader, endpoints, mode)
  writeTexels(reader, block, endpoints, mode, partition, rotation, swapIndices, indices)
}

export function decodeBc7(view, rgba, { width, height, alphaMode, offset }) {
  const reader = new BlockBitReader(view)
  const endpoints = new Uint8Array(24)
  const indices = new Uint8Array(16)
  const block = new Uint8Array(64)
  // Both arrays view RGBA pixels in native byte order, allowing whole-pixel copies.
  const blockPixels = new Uint32Array(block.buffer)
  const outputPixels = new Uint32Array(rgba.buffer)
  for (let blockY = 0; blockY < height; blockY += 4) {
    for (let blockX = 0; blockX < width; blockX += 4) {
      readBlock(reader, offset, block, endpoints, indices)
      offset += 16
      const rows = Math.min(4, height - blockY)
      const columns = Math.min(4, width - blockX)
      for (let y = 0; y < rows; y += 1) {
        const output = (blockY + y) * width + blockX
        for (let x = 0; x < columns; x += 1) {
          outputPixels[output + x] = blockPixels[y * 4 + x]
        }
      }
    }
  }
  if (alphaMode === 3) {
    for (let alpha = 3; alpha < rgba.length; alpha += 4) rgba[alpha] = 255
  }
}
