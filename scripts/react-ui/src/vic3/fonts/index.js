import { FONT_CONFIG, readFontConfig } from './config.js'

const MAX_FAMILIES = 8
const MAX_FACES = 16
const MAX_READS = 40
const MAX_CONFIG_SIZE = 512 * 1024
const MAX_FACE_BYTES = 14 * 1024 * 1024
const MAX_TOTAL_BYTES = 56 * 1024 * 1024
const STYLE_ORDER = ['regular', 'bold', 'italic', 'bold|italic']
let previewNumber = 0

function fontFallback(name) {
  return /open\s*sans|sans|debug|standard_font|roboto|arial/i.test(name) ? 'sans-serif' : 'serif'
}

function fontName(name) {
  return typeof name === 'string' && name.trim() ? name.trim().toLowerCase() : 'ebgaramond'
}

function collectFontStyles(root) {
  const fonts = new Map()
  const nodes = root ? [root] : []
  while (nodes.length) {
    const current = nodes.pop()
    for (const child of current.children ?? []) nodes.push(child)
    if (!current.text) continue
    const { font, fontstyle, bold, italic } = current.props ?? {}
    const name = fontName(font)
    if (!fonts.has(name)) fonts.set(name, new Set(['regular']))
    const styles = fonts.get(name)
    const explicitStyle = String(fontstyle ?? '').toLowerCase()
    const hasBold = bold === 'yes' || explicitStyle.includes('bold') || /#(?:bold|header)(?=\s)/i.test(current.text)
    const hasItalic = italic === 'yes' || explicitStyle.includes('italic') || /#(?:italic|italics|lore)(?=\s)/i.test(current.text)
    if (hasBold) styles.add('bold')
    if (hasItalic) styles.add('italic')
    if (hasBold && hasItalic) styles.add('bold|italic')
  }
  return fonts
}

function fontDiagnostics() {
  const diagnostics = []
  const seen = new Set()
  function report(code, message, file = FONT_CONFIG) {
    const key = JSON.stringify([code, message, file])
    if (seen.has(key)) return
    seen.add(key)
    diagnostics.push({ code, message, file, line: 1 })
  }
  return { diagnostics, report }
}

function resultFor(registry, diagnostics) {
  return {
    diagnostics,
    family(name) {
      const key = fontName(name)
      const faces = registry?.names.get(key) ?? []
      return [...faces.map(face => `"${face}"`), fontFallback(key)].join(',')
    },
    dispose() {
      if (!registry) return
      for (const face of registry.added) registry.fontSet.delete(face)
      registry.added.length = 0
      registry.names.clear()
    },
  }
}

async function readConfig(readFile, language, report) {
  try {
    const file = await readFile(FONT_CONFIG)
    if (file && file.size <= MAX_CONFIG_SIZE) return readFontConfig(await file.text(), language)
    report('font-config', file ? 'Game font configuration exceeds the preview size limit.' : 'Game font configuration is unavailable.')
  } catch {
    report('font-config', 'Game font configuration could not be read.')
  }
  return null
}

function createRegistry(fontSet, readFile, report) {
  return {
    fontSet, readFile, report, names: new Map(), added: [], reads: 0, bytes: 0,
    prefix: `RemisVic3-${Date.now().toString(36)}-${++previewNumber}`,
  }
}

async function addFace(registry, path, alias, style) {
  const { report } = registry
  if (registry.added.length >= MAX_FACES || registry.reads >= MAX_READS) {
    report('font-limit', 'Preview font count or read limit was reached.')
    return false
  }
  registry.reads += 1
  try {
    const file = await registry.readFile(path)
    if (!file) {
      report('font-file', 'Game font file is unavailable.', path)
      return false
    }
    if (file.size > MAX_FACE_BYTES || registry.bytes + file.size > MAX_TOTAL_BYTES) {
      report('font-limit', 'Game font file exceeds the remaining preview font budget.', path)
      return false
    }
    const face = new globalThis.FontFace(alias, await file.arrayBuffer(), {
      weight: style.includes('bold') ? '700' : '400',
      style: style.includes('italic') ? 'italic' : 'normal',
    })
    await face.load()
    registry.fontSet.add(face)
    registry.added.push(face)
    registry.bytes += file.size
    return true
  } catch {
    report('font-file', 'Game font file could not be loaded.', path)
    return false
  }
}

async function loadStyle(registry, family, index, style, paths, localeHasFallback) {
  const cascade = registry.names.get(family) ?? []
  const wanted = localeHasFallback && style === 'regular' ? 2 : 1
  let loaded = 0
  for (const path of paths.slice(0, 5)) {
    if (loaded >= wanted) break
    const alias = `${registry.prefix}-${index}-${loaded}`
    if (await addFace(registry, path, alias, style)) {
      if (!cascade.includes(alias)) cascade.push(alias)
      loaded += 1
    }
  }
  if (loaded) registry.names.set(family, cascade)
}

export async function loadFonts(readFile, language, root) {
  const { diagnostics, report } = fontDiagnostics()
  const fontSet = globalThis.document?.fonts
  const used = collectFontStyles(root)
  if (!used.size) return resultFor(null, diagnostics)
  if (typeof globalThis.FontFace !== 'function' || !fontSet?.add || !fontSet?.delete) {
    report('font-runtime', 'This browser cannot register local preview fonts.')
    return resultFor(null, diagnostics)
  }
  const config = await readConfig(readFile, language, report)
  if (!config) return resultFor(null, diagnostics)
  diagnostics.push(...config.diagnostics)
  if (used.size > MAX_FAMILIES) report('font-limit', `Preview supports up to ${MAX_FAMILIES} font families.`)
  const registry = createRegistry(fontSet, readFile, report)
  const families = [...used.entries()].slice(0, MAX_FAMILIES)
  const localeHasFallback = /^(l_)?(?:simp_chinese|japanese|korean)$/i.test(language)
  for (const style of STYLE_ORDER) {
    for (const [index, [family, styles]] of families.entries()) {
      if (!styles.has(style)) continue
      const paths = config.families.get(family)?.get(style)
      if (paths?.length) await loadStyle(registry, family, index, style, paths, localeHasFallback)
      else if (style === 'regular') report('font-family', `Game font family is unavailable: ${family}`)
    }
  }
  return resultFor(registry, diagnostics)
}
