import { blendModeOf, createTexturePainter, MAX_TEXTURE_LAYERS, textureLayers } from './composition.js'
import { loadTextureImage, releaseSurface } from './images.js'
import { densityOf, frameOf, spriteProperties } from './sprites.js'
import { drawSampleFlag } from '../render/sampleFlags.js'
import { createPortraitCache, silhouette } from './samplePortrait.js'

const MAX_ASSETS = 512
const MAX_TREE_NODES = 20_000
const MAX_DIAGNOSTICS = 250
const MAX_CACHE_PIXELS = 32 * 1024 * 1024
const SUPPORTED_EXTENSIONS = new Set(['dds', 'png', 'jpg', 'jpeg', 'webp'])

function referenceOf(node) {
  const value = node.props?.texture
  if (typeof value !== 'string' || !value.trim()) return null
  const raw = value.trim()
  if (raw.startsWith('[') || raw.startsWith('@')) {
    return { code: 'texture-dynamic', message: `Texture requires game data: ${raw.slice(0, 240)}` }
  }

  const path = raw.replaceAll('\\', '/')
  const segments = path.length <= 500 ? path.split('/') : ['']
  if (/[:*?"<>|]/.test(path) || segments.some((part) => !part || part === '.' || part.endsWith('.') ||
    part.trim() !== part || Array.from(part).some((character) => character.charCodeAt(0) < 32))) {
    return { code: 'texture-path', message: 'Texture path must stay inside the selected local folders.' }
  }

  const extension = /\.([a-z0-9]+)$/i.exec(path)?.[1]?.toLowerCase()
  if (!SUPPORTED_EXTENSIONS.has(extension)) {
    return { code: 'texture-format', message: `Unsupported texture file type: ${path}` }
  }
  return { path, extension }
}

function diagnostic(node, code, message) {
  return { code, message, file: node?.file, line: node?.line }
}

function collectReferences(root) {
  const references = new Map()
  const diagnostics = []
  const unique = new Set()
  const report = (node, code, message) => {
    if (diagnostics.length >= MAX_DIAGNOSTICS) return
    const key = JSON.stringify([node?.file, node?.line, code, message])
    if (unique.has(key)) return
    unique.add(key)
    diagnostics.push(diagnostic(node, code, message))
  }

  const nodes = Array.isArray(root) ? root : [root]
  const stack = []
  for (let index = Math.min(nodes.length, MAX_TREE_NODES) - 1; index >= 0; index -= 1) stack.push(nodes[index])
  const seen = new WeakSet()
  let checked = 0
  let truncated = nodes.length > MAX_TREE_NODES
  while (stack.length && checked < MAX_TREE_NODES) {
    const node = stack.pop()
    if (!node || typeof node !== 'object' || seen.has(node)) continue
    seen.add(node)
    checked += 1

    const reference = node.kind === 'line' ? null : referenceOf(node)
    if (reference?.code) {
      report(node, reference.code, reference.message)
    } else if (reference?.path && !references.has(reference.path)) {
      if (references.size < MAX_ASSETS) references.set(reference.path, { ...reference, node })
      else report(root, 'texture-limit', `Only the first ${MAX_ASSETS} textures are loaded for a preview.`)
    }

    const layers = textureLayers(node)
    if (layers.length > MAX_TEXTURE_LAYERS) report(node, 'texture-limit', `Only the first ${MAX_TEXTURE_LAYERS} texture layers are drawn.`)
    const activeLayers = layers.slice(0, MAX_TEXTURE_LAYERS)
    for (const layer of activeLayers) {
      if (!blendModeOf(layer.props ?? {})) {
        report(layer, 'texture-blend-mode', `Unsupported texture blend mode: ${String(layer.props.blend_mode).slice(0, 80)}`)
      }
    }
    // Static appearance excludes hover, pressed, and other animated state textures.
    const children = node.children ?? []
    const count = Math.min(children.length, MAX_TREE_NODES - stack.length - activeLayers.length)
    if (count < children.length) truncated = true
    for (let index = count - 1; index >= 0; index -= 1) {
      const child = children[index]
      if (child?.kind !== 'state' && child?.kind !== 'modify_texture') stack.push(child)
    }
    for (let index = activeLayers.length - 1; index >= 0; index -= 1) stack.push(activeLayers[index])
  }
  if (stack.length || truncated) report(root, 'texture-limit', 'The preview texture reference scan reached its node limit.')
  return { references, diagnostics, report }
}

export function createTextureStore(readFile) {
  const cache = new Map()
  const painter = createTexturePainter()
  const portraits = createPortraitCache()
  let cachedPixels = 0
  let disposed = false
  let pending = Promise.resolve()

  function textureOf(node) {
    const path = referenceOf(node)?.path
    return path ? cache.get(path) : null
  }

  function prune(references) {
    const previousSize = cache.size
    for (const [path, image] of cache) {
      if (references.has(path)) continue
      cachedPixels -= image.width * image.height
      releaseSurface(image)
      cache.delete(path)
    }
    if (cache.size !== previousSize) {
      portraits.clear()
      painter.clearCache()
    }
  }

  async function readEntry({ path, extension }) {
    try {
      const file = await readFile(path)
      if (disposed) return null
      if (!file) return { code: 'texture-missing', message: `Local texture not found: ${path}` }
      const image = await loadTextureImage(file, extension, MAX_CACHE_PIXELS - cachedPixels)
      if (disposed) {
        releaseSurface(image)
        return null
      }
      cachedPixels += image.width * image.height
      cache.set(path, image)
      painter.clearCache()
      return null
    } catch (error) {
      const detail = String(error?.message ?? error).slice(0, 240)
      return { code: 'texture-decode', message: `Texture could not be loaded: ${path}. ${detail}` }
    }
  }

  function load(root) {
    const task = pending.then(async () => {
      if (disposed) return []
      const { references, diagnostics, report } = collectReferences(root)
      prune(references)
      for (const reference of references.values()) {
        if (disposed) return []
        if (cache.has(reference.path)) continue
        const failure = await readEntry(reference)
        if (disposed) return []
        if (failure) report(reference.node, failure.code, failure.message)
      }
      return diagnostics
    })
    pending = task.catch(() => {})
    return task
  }

  function size(node) {
    if (node.sampleFlag) return { width: 32, height: 20 }
    const image = textureOf(node)
    if (!image) return null
    const props = spriteProperties(node)
    const { width, height } = frameOf(image, props)
    const density = densityOf(props)
    return { width: width / density, height: height / density }
  }

  function draw(context, node, x, y, width, height) {
    if (![x, y, width, height].every(Number.isFinite) || width <= 0 || height <= 0) return false
    if (node.sampleFlag) return drawSampleFlag(context, node.sampleFlag, x, y, width, height)
    const image = textureOf(node)
    if (!image) return false
    const source = node.sampleCamera ? portraits.frame(node, image, cache.get(silhouette), width, height) : image
    return painter.draw(context, node, source, textureOf, x, y, width, height)
  }

  function dispose() {
    disposed = true
    portraits.clear()
    prune(new Map())
    painter.dispose()
  }

  return { load, size, draw, dispose }
}
