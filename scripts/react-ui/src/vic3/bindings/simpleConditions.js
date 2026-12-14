// Split only at the outer comma, with balanced calls and quoted literals.
// Unknown operators stay unresolved. This does not evaluate actions or script.
export function argumentsOf(text) {
  if (text.length > 4096) return [];
  let depth = 0;
  let quoted = false;
  let start = 0;
  const args = [];
  for (let i = 0; i < text.length; i++) {
    const char = text[i];
    if (char === "'") quoted = !quoted;
    else if (!quoted && char === '(') depth++;
    else if (!quoted && char === ')') depth--;
    else if (!quoted && !depth && char === ',') {
      args.push(text.slice(start, i).trim());
      start = i + 1;
    }
    if (depth < 0 || depth > 16 || args.length > 8) return [];
  }
  return depth || quoted ? [] : [...args, text.slice(start).trim()];
}

const equalString = /^EqualTo_string\(\s*GetVariableSystem\.Get\(\s*'([\w.-]+)'\s*\)\s*,\s*'([\w.-]+)'\s*\)$/i;

export function compositeCondition(test, check, flags, depth) {
  if (depth >= 8) return undefined;
  const literal = test.match(equalString);
  if (literal) {
    const [, key, expected] = literal;
    if (flags.has(key)) return flags.get(key) === expected;
    return expected === 'None' ? true : undefined;
  }
  const call = test.match(/^(And|Or)\s*\((.*)\)$/is);
  if (!call) return undefined;
  const args = argumentsOf(call[2]);
  if (args.length !== 2) return undefined;
  const result = args.map(arg => check('[' + arg + ']', 1, depth + 1));
  if (result.includes(undefined)) return undefined;
  return call[1].toLowerCase() === 'and' ? result.every(Boolean) : result.some(Boolean);
}

export function selectedStringKey(expression, visible) {
  const call = expression.match(/^Select_CString\((.+)\)$/is);
  if (!call) return undefined;
  const args = argumentsOf(call[1]);
  if (args.length !== 3) return undefined;
  const active = visible('[' + args[0] + ']', 1);
  if (active === undefined) return undefined;
  return (active ? args[1] : args[2]).match(/^Localize\(\s*'([\w.-]+)'\s*\)$/i)?.[1];
}
