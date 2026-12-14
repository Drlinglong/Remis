import { createSurface, releaseSurface } from './images.js'
import { colorOf, drawSprite, opacityOf, spriteProperties, staticStateOf } from './sprites.js'

export const MAX_TEXTURE_LAYERS = 16
const MAX_COMPOSITION_PIXELS = 2 * 1024 * 1024
const MAX_COMPOSITION_SIDE = 4096
const MAX_CACHED_COMPOSITION_PIXELS = 8 * 1024 * 1024
const MAX_CACHED_COMPOSITIONS = 64
const SPRITE_PROPERTIES = [
  'texture', 'spritetype', 'texture_density', 'framesize', 'frame', 'upframe', 'mirror', 'color',
  'spriteborder', 'spriteborder_left', 'spriteborder_right', 'spriteborder_top', 'spriteborder_bottom',
]

function multiply(base, layer) {
  return base * layer / 255
}

const COLOR_BLENDS = {
  multiply,
  overlay: (base, layer) => base < 128 ? 2 * multiply(base, layer) : 255 - 2 * multiply(255 - base, 255 - layer),
  colordodge: (base, layer) => base === 0 ? 0 : Math.min(255, base * 255 / (255 - layer)),
}

export function blendModeOf(props) {
  const value = typeof props.blend_mode === 'string' ? props.blend_mode.toLowerCase() : 'normal'
  switch (value) {
    case 'normal':
    case 'blend':
      return 'normal'
    case 'mask':
    case 'alphamultiply':
      return 'alphamultiply'
    case 'multiply':
    case 'overlay':
    case 'colordodge':
      return value
    default:
      return null
  }
}

export function tintPixels(pixels, color) {
  for (let index = 0; index < pixels.length; index += 4) {
    pixels[index] *= color[0]
    pixels[index + 1] *= color[1]
    pixels[index + 2] *= color[2]
    pixels[index + 3] *= color[3]
  }
}

export function blendPixels(base, layer, mode, opacity, color) {
  const strength = opacity * color[3]
  const colorBlend = COLOR_BLENDS[mode]
  for (let index = 0; index < base.length; index += 4) {
    const layerOpacity = layer[index + 3] / 255
    if (mode === 'alphamultiply') {
      base[index + 3] *= 1 - strength * (1 - layerOpacity)
      continue
    }

    const amount = strength * layerOpacity
    if (amount === 0) continue
    if (colorBlend) {
      // Tinting and shading affect the existing sprite, including its translucent edges.
      if (base[index + 3] === 0) continue
      for (let channel = 0; channel < 3; channel += 1) {
        const position = index + channel
        const value = base[position]
        const adjusted = colorBlend(value, layer[position] * color[channel])
        base[position] = value + amount * (adjusted - value)
      }
    } else {
      // Source-over for decorative textures such as the separate header borders.
      const surrounding = (1 - amount) * base[index + 3] / 255
      const combined = amount + surrounding
      for (let channel = 0; channel < 3; channel += 1) {
        const position = index + channel
        base[position] = (layer[position] * color[channel] * amount + base[position] * surrounding) / combined
      }
      base[index + 3] = combined * 255
    }
  }
}

export function textureLayers(node) {
  const overrides = new Map()
  for (const child of staticStateOf(node)?.children ?? []) {
    const name = child.props?.name || child.name
    if (child.kind === 'modify_texture' && name) overrides.set(name, child.props)
  }

  const layers = []
  for (const child of node.children ?? []) {
    if (child.kind !== 'modify_texture') continue
    const override = overrides.get(child.props?.name || child.name)
    const props = override ? { ...child.props, ...override } : child.props
    if (props?.visible === 'no' || opacityOf(props?.alpha) === 0) continue
    layers.push(override ? { ...child, props } : child)
    if (layers.length > MAX_TEXTURE_LAYERS) break
  }
  return layers
}

function compositionSize(context, width, height) {
  const matrix = context.getTransform()
  const scaledWidth = width * (Math.hypot(matrix.a, matrix.b) || 1)
  const scaledHeight = height * (Math.hypot(matrix.c, matrix.d) || 1)
  const scale = Math.min(1, MAX_COMPOSITION_SIDE / Math.max(scaledWidth, scaledHeight),
    Math.sqrt(MAX_COMPOSITION_PIXELS / (scaledWidth * scaledHeight)))
  return [Math.max(1, Math.floor(scaledWidth * scale)), Math.max(1, Math.floor(scaledHeight * scale))]
}

function drawSurface(surface, source, props, pixelWidth, pixelHeight, width, height, scratch) {
  // Reset the surface so every layer starts transparent and has an independent transform.
  surface.width = pixelWidth
  surface.height = pixelHeight
  const context = surface.getContext('2d', { willReadFrequently: true })
  if (!context) return null
  context.scale(pixelWidth / width, pixelHeight / height)
  drawSprite(context, source, props, width, height, scratch)
  return context
}

function compositionKey(node, props, layers, width, height, pixelWidth, pixelHeight) {
  return JSON.stringify([
    node.file, node.line, width, height, pixelWidth, pixelHeight,
    SPRITE_PROPERTIES.map((key) => props[key]),
    layers.map(({ props: layer, mode }) => [mode, layer.alpha, ...SPRITE_PROPERTIES.map((key) => layer[key])]),
  ])
}

export function createTexturePainter() {
  let scratch
  let layer
  let cachedPixels = 0
  const compositions = new Map()
  const tileSurface = () => {
    scratch ??= createSurface()
    return scratch
  }

  function evict(key) {
    const surface = compositions.get(key)
    cachedPixels -= surface.width * surface.height
    releaseSurface(surface)
    compositions.delete(key)
  }

  function clearCache() {
    for (const key of compositions.keys()) evict(key)
  }

  function reservePixels(pixels) {
    while (compositions.size >= MAX_CACHED_COMPOSITIONS || cachedPixels + pixels > MAX_CACHED_COMPOSITION_PIXELS) {
      evict(compositions.keys().next().value)
    }
  }

  function draw(context, node, image, textureOf, x, y, width, height) {
    const props = spriteProperties(node)
    const color = colorOf(props.color)
    const tinted = color.some((channel) => channel !== 1)
    const layers = textureLayers(node).slice(0, MAX_TEXTURE_LAYERS).flatMap((child) => {
      const texture = textureOf(child)
      const mode = blendModeOf(child.props ?? {})
      return texture && mode ? [{ props: child.props ?? {}, texture, mode }] : []
    })

    if (!tinted && layers.length === 0) {
      context.save()
      context.translate(x, y)
      drawSprite(context, image, props, width, height, tileSurface)
      context.restore()
      return true
    }

    const [pixelWidth, pixelHeight] = compositionSize(context, width, height)
    const key = compositionKey(node, props, layers, width, height, pixelWidth, pixelHeight)
    const existing = compositions.get(key)
    if (existing) {
      // Promote recently used surfaces without re-reading any pixels.
      compositions.delete(key)
      compositions.set(key, existing)
      context.drawImage(existing, x, y, width, height)
      return true
    }

    reservePixels(pixelWidth * pixelHeight)
    const composite = createSurface()
    const painter = drawSurface(composite, image, props, pixelWidth, pixelHeight, width, height, tileSurface)
    if (!painter) {
      releaseSurface(composite)
      return false
    }

    const pixels = painter.getImageData(0, 0, pixelWidth, pixelHeight)
    if (tinted) tintPixels(pixels.data, color)
    for (const { props: layerProps, texture, mode } of layers) {
      layer ??= createSurface()
      const layerPainter = drawSurface(layer, texture, layerProps, pixelWidth, pixelHeight, width, height, tileSurface)
      if (!layerPainter) continue
      const layerPixels = layerPainter.getImageData(0, 0, pixelWidth, pixelHeight)
      blendPixels(pixels.data, layerPixels.data, mode, opacityOf(layerProps.alpha), colorOf(layerProps.color))
    }
    painter.putImageData(pixels, 0, 0)
    cachedPixels += pixelWidth * pixelHeight
    compositions.set(key, composite)
    context.drawImage(composite, x, y, width, height)
    return true
  }

  function dispose() {
    clearCache()
    for (const surface of [scratch, layer]) {
      if (surface) releaseSurface(surface)
    }
    scratch = undefined
    layer = undefined
  }

  return { draw, clearCache, dispose }
}
