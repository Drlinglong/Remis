function finiteNumber(value, fallback) {
  if (typeof value !== 'string' || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(value.trim())) return fallback
  const result = Number(value)
  return Number.isFinite(result) ? result : fallback
}

export function staticStateOf(node) {
  return node.children?.findLast((child) => child.kind === 'state' && (child.props?.name ?? child.name) === '_show')
}

export function spriteProperties(node) {
  const props = node.props ?? {}
  const state = staticStateOf(node)?.props
  return state ? { ...props, frame: state.frame ?? props.frame, color: state.color ?? props.color } : props
}

export function densityOf(props) {
  const value = finiteNumber(props.texture_density, 1)
  return value > 0 ? Math.max(1 / 64, Math.min(256, value)) : 1
}

export function frameOf(image, props) {
  const [frameWidth, frameHeight] = Array.isArray(props.framesize) ? props.framesize : []
  const width = Math.floor(finiteNumber(frameWidth, image.width))
  const height = Math.floor(finiteNumber(frameHeight, image.height))
  if (width <= 0 || height <= 0 || width > image.width || height > image.height) {
    return { x: 0, y: 0, width: image.width, height: image.height }
  }

  const columns = Math.floor(image.width / width)
  const rows = Math.floor(image.height / height)
  const requested = Math.trunc(finiteNumber(props.frame ?? props.upframe, 1)) - 1
  const frame = requested >= 0 && requested < columns * rows ? requested : 0
  return { x: (frame % columns) * width, y: Math.floor(frame / columns) * height, width, height }
}

function nonnegative(value, fallback = 0) {
  return Math.max(0, finiteNumber(value, fallback))
}

function fitPair(before, after, limit) {
  if (before + after <= limit) return [before, after]
  const first = limit * (before / (before + after))
  return [first, limit - first]
}

function splitAxis(source, destination, first, last, density) {
  const [sampleFirst, sampleLast] = fitPair(first, last, source - 1)
  const before = Math.round(sampleFirst)
  const after = Math.min(source - 1 - before, Math.round(sampleLast))
  const [start, end] = fitPair(before / density, after / density, destination)
  return {
    source: [0, before, source - after, source],
    destination: [0, start, destination - end, destination],
  }
}

export function spritePatches(frame, props, width, height) {
  const type = typeof props.spritetype === 'string' ? props.spritetype.toLowerCase() : ''
  if (type !== 'corneredtiled' && type !== 'corneredstretched') {
    return [{ source: [frame.x, frame.y, frame.width, frame.height], destination: [0, 0, width, height] }]
  }

  const density = densityOf(props)
  const [borderX, borderY] = Array.isArray(props.spriteborder) ? props.spriteborder : []
  const horizontal = splitAxis(frame.width, width,
    nonnegative(props.spriteborder_left, nonnegative(borderX)), nonnegative(props.spriteborder_right, nonnegative(borderX)), density)
  const vertical = splitAxis(frame.height, height,
    nonnegative(props.spriteborder_top, nonnegative(borderY)), nonnegative(props.spriteborder_bottom, nonnegative(borderY)), density)
  const tiled = type === 'corneredtiled'
  const patches = []
  for (let row = 0; row < 3; row += 1) {
    const sy = vertical.source[row]
    const sh = vertical.source[row + 1] - sy
    const dy = vertical.destination[row]
    const dh = vertical.destination[row + 1] - dy
    for (let column = 0; column < 3; column += 1) {
      const sx = horizontal.source[column]
      const sw = horizontal.source[column + 1] - sx
      const dx = horizontal.destination[column]
      const dw = horizontal.destination[column + 1] - dx
      if (sw <= 0 || sh <= 0 || dw <= 0 || dh <= 0) continue
      patches.push({
        source: [frame.x + sx, frame.y + sy, sw, sh],
        destination: [dx, dy, dw, dh],
        tileX: tiled && column === 1 ? sw / density : 0,
        tileY: tiled && row === 1 ? sh / density : 0,
      })
    }
  }
  return patches
}

function drawTile(context, image, patch, scratch) {
  const [sx, sy, sw, sh] = patch.source
  const [dx, dy, dw, dh] = patch.destination
  let tile = image
  if (sx !== 0 || sy !== 0 || sw !== image.width || sh !== image.height) {
    tile = scratch()
    tile.width = sw
    tile.height = sh
    const tileContext = tile.getContext('2d')
    if (!tileContext) return false
    tileContext.drawImage(image, sx, sy, sw, sh, 0, 0, sw, sh)
  }

  const pattern = context.createPattern(tile, 'repeat')
  if (!pattern) return false
  const horizontal = (patch.tileX || dw) / sw
  const vertical = (patch.tileY || dh) / sh
  context.save()
  context.translate(dx, dy)
  context.scale(horizontal, vertical)
  context.fillStyle = pattern
  context.fillRect(0, 0, dw / horizontal, dh / vertical)
  context.restore()
  return true
}

export function drawSprite(context, image, props, width, height, scratch) {
  const frame = frameOf(image, props)
  const horizontal = props.mirror === 'horizontal' || props.mirror === 'both'
  const vertical = props.mirror === 'vertical' || props.mirror === 'both'
  context.save()
  if (horizontal || vertical) {
    context.translate(horizontal ? width : 0, vertical ? height : 0)
    context.scale(horizontal ? -1 : 1, vertical ? -1 : 1)
  }
  for (const patch of spritePatches(frame, props, width, height)) {
    if ((patch.tileX || patch.tileY) && drawTile(context, image, patch, scratch)) continue
    context.drawImage(image, ...patch.source, ...patch.destination)
  }
  context.restore()
}

export function opacityOf(value) {
  return Math.min(1, nonnegative(value, 1))
}

export function colorOf(value) {
  const channels = Array.isArray(value) ? value : []
  if (channels.length < 3) return [1, 1, 1, 1]
  return [opacityOf(channels[0]), opacityOf(channels[1]), opacityOf(channels[2]), opacityOf(channels[3])]
}
