const EXTENSIONS_BY_ROOT = new Map([
  ['gui', new Set(['.gui'])],
  ['events', new Set(['.txt'])],
  ['common', new Set(['.txt'])],
  ['localization', new Set(['.yml'])],
  ['fonts', new Set(['.font', '.ttf', '.otf', '.woff', '.woff2'])],
  ['gfx', new Set(['.dds', '.tga', '.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.tif', '.tiff', '.ico', '.avif'])],
])
export const PREVIEW_ROOTS = [...EXTENSIONS_BY_ROOT.keys()]
const definitions = new Set(['customizable_localization', 'buildings'])

const MAX_PATH_LENGTH = 1_024
const MAX_SEGMENTS = 64
const UNSAFE_TEXT = /[:*?"<>|]|%(?:00|2e|2f|5c)/i
const LOC_SUFFIX = /(?:^|[._-])l_([a-z][a-z0-9_]*)\.yml$/i
const GAME_LANGUAGES = new Set(`
  braz_por english french german japanese korean polish russian simp_chinese spanish turkish
`.trim().split(/\s+/))

export function parseRelativePath(path) {
  if (typeof path !== 'string' || !path || path.length > MAX_PATH_LENGTH || UNSAFE_TEXT.test(path)) return null
  for (let index = 0; index < path.length; index += 1) {
    const code = path.charCodeAt(index)
    if (code < 32 || code === 127) return null
  }
  const parts = path.replaceAll('\\', '/').split('/')
  if (parts.length > MAX_SEGMENTS || parts.some(part => !part || part !== part.trim() || part.endsWith('.'))) return null
  return parts
}

export function normalizePreviewPath(path) {
  const parts = parseRelativePath(path)
  if (!parts) return null
  parts[0] = parts[0].toLowerCase()
  if (parts[0] === 'common' && !definitions.has(parts[1]?.toLowerCase())) return null
  return EXTENSIONS_BY_ROOT.has(parts[0]) ? parts : null
}

export function allowedExtension(root, extension) {
  return EXTENSIONS_BY_ROOT.get(root)?.has(extension.toLowerCase()) === true
}

export function fileExtension(name) {
  return name.slice(Math.max(name.lastIndexOf('.'), 0)).toLowerCase()
}

export function isPreviewFile(parts) {
  if (parts[0] === 'common' && !definitions.has(parts[1]?.toLowerCase())) return false
  return parts.length >= 2 && allowedExtension(parts[0], fileExtension(parts.at(-1)))
}

export function flatFilePath(name) {
  const parts = parseRelativePath(name)
  if (parts?.length !== 1) return null
  const extension = fileExtension(name)
  if (extension === '.gui') return ['gui', name]
  if (extension === '.txt') return ['events', name]
  if (extension !== '.yml') return null
  const exactLanguage = name.slice(0, -extension.length).toLowerCase()
  const language = LOC_SUFFIX.exec(name)?.[1].toLowerCase()
    || (GAME_LANGUAGES.has(exactLanguage) ? exactLanguage : '')
  return language ? ['localization', language, name] : ['localization', name]
}

export function previewPrefix(prefix, extension) {
  const parts = normalizePreviewPath(prefix)
  if (!parts || (extension != null && typeof extension !== 'string')) return null
  if (extension && !allowedExtension(parts[0], extension)) return null
  return parts
}
