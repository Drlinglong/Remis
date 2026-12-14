const ENTRY = /^\s*([^\s:#]+):\d*\s*"((?:\\.|[^"\\])*)"\s*(?:#.*)?$/
const ESCAPES = { n: '\n', r: '\r', t: '\t', '"': '"', '\\': '\\' }

export function readLocalization(files) {
  const strings = new Map()
  for (const { text } of files) {
    for (const line of text.split(/\r?\n/)) {
      const match = ENTRY.exec(line)
      if (match) {
        const [, key, value] = match
        strings.set(key, value.replace(/\\(.)/g, (raw, escaped) => ESCAPES[escaped] ?? raw))
      }
    }
  }
  return strings
}
