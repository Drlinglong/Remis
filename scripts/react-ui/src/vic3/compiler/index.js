import { expandGuiRoot, traceGuiType } from './expandGui.js'
import { createDiagnostics, parseParadoxScript } from './paradoxScript.js'
import { createValueResolver, lexicalScope } from './variables.js'

export { parseParadoxScript } from './paradoxScript.js'

const MAX_FILES = 2_048
const MAX_INPUT_LENGTH = 48 * 1024 * 1024
const REGISTERED_DIRECTIVES = new Set(['type', 'template'])
const ignoreDiagnostic = () => {}

function parseCatalog(files, report) {
  const types = new Map()
  const templates = new Map()
  const records = []
  let totalLength = 0

  function indexEntries(entries, scope, topLevel = true) {
    for (const entry of entries) {
      if (entry.kind === 'directive' && entry.keyword === 'types') {
        indexEntries(entry.value.entries, lexicalScope(entry.value.entries, scope), false)
      } else if (entry.kind === 'directive' && REGISTERED_DIRECTIVES.has(entry.keyword)) {
        const { keyword, name: type } = entry
        const isType = keyword === 'type'
        const index = isType ? types : templates
        const key = type.toLowerCase()
        const record = { entry, scope, type, isType }
        if (index.has(key)) report(`duplicate_${keyword}`, `Duplicate GUI ${keyword} "${type}". Using the first declaration.`, entry)
        else index.set(key, record)
        if (isType) records.push(record)
      } else if (topLevel && entry.kind === 'assignment' && entry.value.kind === 'block' && !entry.key.startsWith('@')) {
        records.push({ entry, scope, type: entry.key, isType: false })
      } else if (entry.kind === 'atom' || entry.kind === 'block') {
        report('syntax', 'Expected a GUI declaration or top-level control.', entry)
      }
    }
  }

  for (const [index, file] of files.entries()) {
    if (typeof file?.path !== 'string' || typeof file.text !== 'string') {
      report('invalid_source', 'A GUI source needs a path and text.')
      continue
    }
    totalLength += file.text.length
    if (index >= MAX_FILES || totalLength > MAX_INPUT_LENGTH) {
      report('parse_limit', 'GUI input exceeded the file or total size limit.', { file: file.path })
      break
    }
    const parsed = parseParadoxScript(file)
    for (const diagnostic of parsed.diagnostics) report(diagnostic.code, diagnostic.message, diagnostic)
    indexEntries(parsed.entries, lexicalScope(parsed.entries))
  }

  return { types, templates, records }
}

// Callers provide the effective files in load order, with physical overrides
// already resolved. Parsing once retains source locations across lazy previews.
export function compileGui(files) {
  const { diagnostics, report } = createDiagnostics()
  const { types, templates, records } = parseCatalog(files, report)
  const rootsById = new Map()
  const resolveName = createValueResolver(ignoreDiagnostic)

  const roots = records.map(record => {
    const { entry, scope, type, isType } = record
    const { file, line, column } = entry
    const id = `${file}:${line}:${column}`
    rootsById.set(id, record)
    const { kind } = traceGuiType(type, types, ignoreDiagnostic, entry, isType ? record : undefined)
    const directName = entry.value.entries.findLast(part => part.kind === 'assignment'
      && part.key.toLowerCase() === 'name' && part.value.kind === 'scalar')
    const name = isType ? type : directName && resolveName(directName.value, lexicalScope(entry.value.entries, scope))
    return { id, name: name || type, kind, file, line, ...(isType ? { isType } : {}) }
  })

  function expand(id, options) {
    const record = rootsById.get(id)
    if (record) return expandGuiRoot(record, types, templates, options)
    return { root: null, diagnostics: [{ code: 'unknown_root', message: 'Unknown GUI preview root.', file: '', line: 1 }] }
  }

  return { roots, diagnostics, expand }
}
