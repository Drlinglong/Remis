const LOCALIZATION_KEY = /^[\w.-]+$/
const LOCALIZE_CALL = /^Localize\(\s*'([\w.-]+)'\s*\)$/i
const DOLLAR_REFERENCE = /^([\w.-]+)(?:\|([^$]+))?$/
const MAX_REFERENCES = 256
const MAX_TEXT_LENGTH = 64_000
const MAX_LOCALIZATION_DEPTH = 12

function readExpression(text, start) {
  let depth = 0
  let quote = ''
  for (let offset = start; offset < text.length; offset += 1) {
    const char = text[offset]
    if (quote) {
      if (char === '\\') offset += 1
      else if (char === quote) quote = ''
    } else if (char === '"' || char === "'") {
      quote = char
    } else if (char === '[') {
      depth += 1
    } else if (char === ']') {
      depth -= 1
      if (depth === 0) return offset
    }
  }
  return -1
}

function resolveReference(token, stack, context) {
  if (token.startsWith('[')) {
    const expression = token.slice(1, -1).trim()
    const normalized = expression.toLowerCase()
    if (context.bindings.has(normalized)) return context.bindings.get(normalized)
    const localize = LOCALIZE_CALL.exec(expression)
    if (localize) return lookup(localize[1], token, stack, context)
    const selected = context.textKey?.(expression)
    if (selected !== undefined) return selected ? lookup(selected, token, stack, context) : ''
    context.report('runtime-expression', `Expression needs game data: ${token}`)
    return token
  }
  const reference = DOLLAR_REFERENCE.exec(token.slice(1, -1))
  if (!reference) return token
  const [, key, formatting] = reference
  if (formatting) {
    context.report('runtime-format', `Localization formatting needs the game formatter: ${token}`)
    return token
  }
  return lookup(key, token, stack, context)
}

function expandText(text, stack, context) {
  if (text.length > MAX_TEXT_LENGTH) {
    context.report('text-limit', `Preview text exceeds ${MAX_TEXT_LENGTH} characters.`)
    text = text.slice(0, MAX_TEXT_LENGTH)
  }
  let result = ''
  let offset = 0
  let start
  while (offset < text.length && (start = text.slice(offset).search(/[[$]/)) !== -1) {
    start += offset
    const isExpression = text[start] === '['
    const end = isExpression ? readExpression(text, start) : text.indexOf('$', start + 1)
    if (isExpression && end === -1) break
    if (!isExpression && (end === -1 || !DOLLAR_REFERENCE.test(text.slice(start + 1, end)))) {
      result += text.slice(offset, start + 1)
      offset = start + 1
      continue
    }
    result += text.slice(offset, start)
    if (context.remaining <= 0 || result.length >= MAX_TEXT_LENGTH) {
      context.report('text-limit', `Preview text exceeds ${MAX_REFERENCES} references or ${MAX_TEXT_LENGTH} characters.`)
      return (result + text.slice(start)).slice(0, MAX_TEXT_LENGTH)
    }
    context.remaining -= 1
    result += resolveReference(text.slice(start, end + 1), stack, context)
    offset = end + 1
  }
  result += text.slice(offset)
  if (result.length > MAX_TEXT_LENGTH) {
    context.report('text-limit', `Preview text exceeds ${MAX_TEXT_LENGTH} characters.`)
  }
  return result.slice(0, MAX_TEXT_LENGTH)
}

function lookup(key, original, stack, context) {
  if (stack.includes(key) || stack.length >= MAX_LOCALIZATION_DEPTH) {
    context.report('localization-recursion', `Localization reference cannot be expanded: ${key}`)
    return original
  }
  if (!context.strings.has(key)) {
    context.report('missing-localization', `Localization key is unavailable: ${key}`)
    return original
  }
  return expandText(context.strings.get(key), [...stack, key], context)
}

export function resolveText(value, { strings, bindings = new Map(), report, localized = false, textKey }) {
  const context = { strings, bindings, report, textKey, remaining: MAX_REFERENCES }
  if (localized && LOCALIZATION_KEY.test(value)) return lookup(value, value, [], context)
  return expandText(value, [], context)
}
