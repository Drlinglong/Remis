const scopeTest = /^([\w.]+\.MakeScope)\.Var\(\s*'([^']+)'\s*\)\.IsSet$/i;
const characterContext = /^\[\s*([\w.]+\.MakeScope)\.GetVariable\(\s*'([^']+)'\s*\)\.GetCharacter\s*\]$/i;

function variableKey(match) {
  if (!match) return undefined;
  return `${match[1]}.Var('${match[2]}')`;
}

export function scopeTestKey(test) {
  return variableKey(scopeTest.exec(test));
}

export function characterContextKey(value) {
  return typeof value === 'string' ? variableKey(characterContext.exec(value.trim())) : undefined;
}

export function findCharacterSlots(root, condition) {
  const tested = new Set();
  const references = new Map();
  const guarded = new Set();

  function visit(node) {
    if (/^(no|false|0)$/i.test(node.props.visible)) return;
    const rule = condition(node.props.visible);
    const test = scopeTestKey(rule?.test);
    if (test) tested.add(test);
    const localGuard = test && !guarded.has(test);
    if (localGuard) guarded.add(test);

    const key = characterContextKey(node.props.datacontext);
    if (key) references.set(key, references.get(key) || !guarded.has(key));
    for (const child of node.children) visit(child);

    if (localGuard) guarded.delete(test);
  }

  if (root) visit(root);
  // A stored character with no availability guard is the intended focal
  // portrait. Keep one example occupied and let other slots start empty.
  const slots = [...references].filter(([key]) => tested.has(key));
  const primary = (slots.find(([, unguarded]) => unguarded) ?? slots[0])?.[0];
  return new Map(slots.map(([key]) => [key, key === primary ? 'set' : 'unset']));
}
