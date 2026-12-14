const MAX_SOURCE_LENGTH = 8 * 1024 * 1024
const MAX_TOKENS = 1_000_000
const MAX_DEPTH = 96
const DIRECTIVES = new Set(['types', 'type', 'template', 'block', 'blockoverride', 'layer'])
const PREFIXED_BLOCKS = new Set(['rgb', 'rgba', 'hsv', 'hsv360', 'hex', 'list'])
const UNQUOTED = /[^\s{}#"=<>]+/y
const WHITESPACE = /\s/y
const OPERATORS = new Set(['=', '!', '?', '<', '>'])

function readQuoted(text, start, end) {
  let position = start + 1
  let pieceStart = position
  let value = ''
  while (position < end) {
    const char = text[position++]
    if (char === '"') {
      return { value: value + text.slice(pieceStart, position - 1), position, closed: true }
    }
    if (char === '\\' && ['"', '\\'].includes(text[position])) {
      value += text.slice(pieceStart, position - 1) + text[position++]
      pieceStart = position
    }
  }
  return { value: value + text.slice(pieceStart, end), position, closed: false }
}

function createLexer(text, file, report) {
  const end = Math.min(text.length, MAX_SOURCE_LENGTH)
  const lastFormulaBracket = text.lastIndexOf(']', end - 1)
  let position = 0
  let line = 1
  let lineStart = 0
  let count = 0

  function advance(to) {
    while (position < to) {
      const char = text[position++]
      if (char === '\n' || (char === '\r' && text[position] !== '\n')) {
        line += 1
        lineStart = position
      }
    }
  }

  function next() {
    while (position < end) {
      WHITESPACE.lastIndex = position
      if (WHITESPACE.test(text)) {
        advance(position + 1)
      } else if (text[position] === '#') {
        while (position < end && text[position] !== '\n' && text[position] !== '\r') position += 1
      } else {
        break
      }
    }

    const source = { file, line, column: position - lineStart + 1 }
    if (position >= end || count >= MAX_TOKENS) {
      if (count === MAX_TOKENS || end < text.length) {
        report('parse_limit', 'Script input exceeded the parser limit.', source)
      }
      return { ...source, kind: 'eof' }
    }
    count += 1

    const char = text[position]
    if (char === '{' || char === '}') {
      position += 1
      return { ...source, kind: char }
    }
    if (char === '"') {
      const quoted = readQuoted(text, position, end)
      advance(quoted.position)
      if (!quoted.closed) report('syntax', 'Unterminated quoted string.', source)
      return { ...source, kind: 'token', value: quoted.value, quoted: true }
    }
    if (OPERATORS.has(char) && (char !== '!' && char !== '?' || text[position + 1] === '=')) {
      const start = position++
      if (text[position] === '=') position += 1
      return { ...source, kind: 'operator', value: text.slice(start, position) }
    }
    if (char === '@' && text[position + 1] === '[') {
      const start = position
      const closingBracket = start < lastFormulaBracket ? text.indexOf(']', start + 2) : -1
      if (closingBracket < 0 || closingBracket >= end) {
        report('syntax', 'Unterminated arithmetic expression.', source)
        while (position < end && !/[\s{}]/.test(text[position])) position += 1
      } else {
        advance(closingBracket + 1)
        if (text[position] === '%') position += 1
      }
      return { ...source, kind: 'token', value: text.slice(start, position), quoted: false }
    }
    UNQUOTED.lastIndex = position
    const chunk = UNQUOTED.exec(text)?.[0] || char
    let value = chunk.slice(0, end - position)
    // A comparison suffix can touch its key, as in `value!=0` or `value?=0`.
    if (text[position + value.length] === '=' && /[!?]$/.test(value)) value = value.slice(0, -1)
    position += value.length
    return { ...source, kind: 'token', value, quoted: false }
  }

  return next
}

export function createDiagnostics(limit = 200) {
  const diagnostics = []
  const seen = new Set()
  function report(code, message, { file = '', line = 1 } = {}) {
    if (diagnostics.length > limit) return
    if (diagnostics.length === limit) {
      diagnostics.push({ code: 'diagnostic_limit', message: 'Additional diagnostics were omitted.', file, line })
      return
    }
    const key = JSON.stringify([code, message, file, line])
    if (seen.has(key)) return
    seen.add(key)
    diagnostics.push({ code, message, file, line })
  }
  return { diagnostics, report }
}

// Entries stay ordered and preserve repeated keys. A block can contain both
// assignments and bare atoms, so vector interpretation is left to its caller.
export function parseParadoxScript({ path: file = '', text = '' }) {
  const { diagnostics, report } = createDiagnostics()
  const next = createLexer(text, file, report)
  const ahead = []
  function peek(offset = 0) {
    while (ahead.length <= offset) ahead.push(next())
    return ahead[offset]
  }
  function take() {
    return ahead.length ? ahead.shift() : next()
  }

  function readBlock(depth) {
    const { kind: _kind, ...source } = take()
    if (depth >= MAX_DEPTH) {
      report('parse_limit', 'Block nesting exceeded the parser limit.', source)
      let nesting = 1
      while (nesting && peek().kind !== 'eof') {
        const { kind } = take()
        if (kind === '{') nesting += 1
        if (kind === '}') nesting -= 1
      }
      return { ...source, kind: 'block', entries: [] }
    }
    const entries = readEntries(depth + 1)
    if (peek().kind === '}') take()
    else report('syntax', 'Unclosed block.', source)
    return { ...source, kind: 'block', entries }
  }

  function readAssignment(first, depth) {
    const { value: key, quoted: _quoted, kind: _kind, ...source } = first
    const { value: operator } = take()
    const nextToken = peek()
    let value
    if (nextToken.kind === '{') value = readBlock(depth)
    else if (nextToken.kind === 'token' && peek(1).kind !== 'operator') {
      const token = take()
      if (!token.quoted && PREFIXED_BLOCKS.has(token.value.toLowerCase()) && peek().kind === '{') {
        value = { ...readBlock(depth), prefix: token.value }
      } else {
        value = { ...token, kind: 'scalar' }
      }
    } else {
      report('syntax', `Expected a value for "${key}".`, source)
      return null
    }
    return { ...source, kind: 'assignment', key, operator, value }
  }

  function readDirective(first, keyword, depth) {
    if (peek().kind === 'operator') take()
    const name = take().value
    let base
    if (keyword === 'type') {
      take()
      base = take().value
    } else if (peek().kind === 'operator') take()
    const { value: _value, kind: _kind, quoted: _quoted, ...source } = first
    return { ...source, kind: 'directive', keyword, name, base, value: readBlock(depth) }
  }

  function isDirective(keyword) {
    if (!DIRECTIVES.has(keyword)) return false
    const offset = Number(peek().value === '=')
    if (peek(offset).kind !== 'token') return false
    if (keyword === 'type') {
      return peek(offset + 1).value === '=' && peek(offset + 2).kind === 'token' && peek(offset + 3).kind === '{'
    }
    return peek(offset + 1).kind === '{' || (peek(offset + 1).value === '=' && peek(offset + 2).kind === '{')
  }

  function readEntry(depth) {
    if (peek().kind === '{') return readBlock(depth)
    const first = take()
    if (first.kind !== 'token') {
      report('syntax', 'Unexpected operator or closing brace.', first)
      return null
    }
    const keyword = first.value.toLowerCase()
    if (!first.quoted && isDirective(keyword)) return readDirective(first, keyword, depth)
    if (peek().kind === 'operator') return readAssignment(first, depth)
    return { ...first, kind: 'atom' }
  }

  function readEntries(depth) {
    const entries = []
    while (peek().kind !== 'eof' && !(depth && peek().kind === '}')) {
      const entry = readEntry(depth)
      if (entry) entries.push(entry)
    }
    return entries
  }

  return { entries: readEntries(0), diagnostics }
}
