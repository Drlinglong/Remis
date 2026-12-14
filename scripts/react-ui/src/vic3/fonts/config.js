import { parseParadoxScript } from '../compiler/paradoxScript.js'

export const FONT_CONFIG = 'fonts/fonts.font'

function assigned(entries, key) {
  return entries.filter(entry => entry.kind === 'assignment' && entry.key === key).map(entry => entry.value)
}

function scalar(entries, key) {
  const value = assigned(entries, key).findLast(entry => entry.kind === 'scalar')
  return value?.value
}

function blocks(entries, key) {
  return assigned(entries, key).filter(entry => entry.kind === 'block').map(entry => entry.entries)
}

function atoms(entries, key) {
  return blocks(entries, key).flatMap(parts => parts.filter(entry => entry.kind === 'atom').map(entry => entry.value))
}

function safeFontPath(value) {
  const path = value.replaceAll('\\', '/')
  if (!/^fonts\/(?:[\w .-]+\/)*[\w .-]+\.(?:otf|ttf|woff2?)$/i.test(path)) return undefined
  if (path.split('/').some(part => part === '.' || part === '..' || part.trim() !== part)) return undefined
  return path
}

function readFontFiles(entries, language) {
  const groups = blocks(entries, 'group').map(group => ({
    languages: atoms(group, 'languages').map(tag => tag.toLowerCase()),
    files: atoms(group, 'files').map(safeFontPath).filter(Boolean),
  }))
  const selected = groups.find(group => group.languages.includes(language))
    ?? groups.find(group => group.languages.length === 0)
    ?? groups.find(group => group.languages.includes('l_english'))
    ?? groups[0]
  return [...new Set(selected?.files ?? [])]
}

export function readFontConfig(text, language) {
  const tag = `l_${language.toLowerCase().replace(/^l_/, '')}`
  const { entries, diagnostics } = parseParadoxScript({ path: FONT_CONFIG, text })
  const fileGroups = new Map()
  for (const part of blocks(entries, 'fontfiles')) {
    const name = scalar(part, 'name')?.toLowerCase()
    if (name) fileGroups.set(name, readFontFiles(part, tag))
  }
  const families = new Map()
  for (const part of blocks(entries, 'font')) {
    const name = scalar(part, 'name')?.toLowerCase()
    if (!name) continue
    const styles = new Map()
    for (const style of blocks(part, 'fontstyle')) {
      const key = scalar(style, 'style')?.toLowerCase().split('|').sort().join('|')
      const group = scalar(style, 'fontfiles')?.toLowerCase()
      if (key && fileGroups.has(group)) styles.set(key, fileGroups.get(group))
    }
    families.set(name, styles)
  }
  return { families, diagnostics }
}
