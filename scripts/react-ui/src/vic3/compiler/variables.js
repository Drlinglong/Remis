const MAX_REFERENCE_DEPTH = 40
const MAX_FORMULA_LENGTH = 512
const REFERENCE = /^@([a-z0-9_]+)(%)?$/i
const FORMULA = /^@\[([^\]]*)\](%)?$/
const FORMULA_TOKEN = /\s*(\d+(?:\.\d*)?|\.\d+|@?[a-z_]\w*|[()+*/%-])/iy
const NUMERIC = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/
const PRODUCT_OPERATORS = new Set(['*', '/', '%'])
const SUM_OPERATORS = new Set(['+', '-'])

export function lexicalScope(entries, parent = null) {
  const variables = new Map()
  for (const entry of entries) {
    if (entry.kind === 'assignment' && entry.key.startsWith('@')) {
      variables.set(entry.key.toLowerCase(), entry.value)
    }
  }
  return { variables, parent }
}

function findVariable(name, scope) {
  for (let owner = scope; owner; owner = owner.parent) {
    if (owner.variables.has(name)) return { token: owner.variables.get(name), owner }
  }
  return null
}

function tokenizeFormula(formula) {
  const input = formula.trim()
  if (input.length > MAX_FORMULA_LENGTH) return null
  const tokens = []
  let index = 0
  while (index < input.length) {
    FORMULA_TOKEN.lastIndex = index
    const match = FORMULA_TOKEN.exec(input)
    if (!match) return null
    tokens.push(match[1])
    index = FORMULA_TOKEN.lastIndex
  }
  return tokens
}

function evaluateFormula(formula, resolveName) {
  const tokens = tokenizeFormula(formula)
  if (!tokens) return NaN
  let index = 0

  function readTerm(depth) {
    if (depth >= MAX_REFERENCE_DEPTH) return NaN
    const token = tokens[index++]
    if (token === '(') {
      const value = readSum(depth + 1)
      return tokens[index++] === ')' ? value : NaN
    }
    if (token === '-') return -readTerm(depth + 1)
    if (token === '+') return readTerm(depth + 1)
    if (NUMERIC.test(token)) return Number(token)
    if (token && /^@?[a-z_]/i.test(token)) return resolveName(token.replace(/^@/, ''))
    return NaN
  }

  function readProduct(depth) {
    let value = readTerm(depth)
    while (PRODUCT_OPERATORS.has(tokens[index])) {
      const operator = tokens[index++]
      const right = readTerm(depth)
      if (operator === '*') value *= right
      else if (operator === '/') value /= right
      else value %= right
    }
    return value
  }

  function readSum(depth) {
    let value = readProduct(depth)
    while (SUM_OPERATORS.has(tokens[index])) {
      const operator = tokens[index++]
      const right = readProduct(depth)
      value += operator === '+' ? right : -right
    }
    return value
  }

  const result = readSum(0)
  return index === tokens.length && Number.isFinite(result) ? result : NaN
}

// A variable is evaluated in its declaration's lexical scope, even when a
// shared type or template is used in another file with similarly named locals.
export function createValueResolver(report, spend = () => true) {
  const memo = new WeakMap()
  const active = new Set()

  function resolveName(name, scope, source) {
    const variable = findVariable(`@${name.toLowerCase()}`, scope)
    if (variable?.token.kind !== 'scalar') {
      report('unknown_variable', `Unresolved GUI variable "@${name}".`, source)
      return undefined
    }
    const { token, owner } = variable
    if (active.has(token) || active.size >= MAX_REFERENCE_DEPTH) {
      report('variable_cycle', `Cyclic or excessively deep GUI variable "@${name}".`, source)
      return undefined
    }
    if (memo.has(token)) return memo.get(token)
    active.add(token)
    const value = resolve(token, owner)
    active.delete(token)
    memo.set(token, value)
    return value
  }

  function resolve(token, scope) {
    const { value } = token
    if (token.quoted || !value.startsWith('@') || !spend(token)) return value
    const reference = REFERENCE.exec(value)
    if (reference) {
      const resolved = resolveName(reference[1], scope, token)
      return resolved === undefined ? value : resolved + (reference[2] || '')
    }
    const formula = FORMULA.exec(value)
    if (!formula) return value
    const result = evaluateFormula(formula[1], name => {
      const resolved = resolveName(name, scope, token)
      return NUMERIC.test(resolved) ? Number(resolved) : NaN
    })
    if (Number.isFinite(result)) return String(result) + (formula[2] || '')
    report('invalid_expression', 'Unable to resolve GUI arithmetic expression.', token)
    return value
  }

  return resolve
}
