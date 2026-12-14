import { characterContextKey, findCharacterSlots, scopeTestKey } from './characterSlots.js';
import { compositeCondition, selectedStringKey } from './simpleConditions.js';

// Read a small subset of GUI visibility predicates. Never execute a script,
// including onclick actions or ScriptedGui effects. The requested window itself
// is open even if a runtime flag would normally be required to get to it.
const flagPredicate = /^GetVariableSystem\.(Exists|HasValue)\(\s*'([^']+)'\s*(?:,\s*'([^']+)'\s*)?\)$/i;
const emptyList = /^IsDataModelEmpty\(.+\)$/i;
const noItems = /^GreaterThan_int32\(\s*GetDataModelSize\(.+\)\s*,\s*'\(int32\)0'\s*\)$/i;
const tab = /^InformationPanel\.IsTabSelected\(\s*'([\w.-]+)'\s*\)$/i;
const scopeValue = /^EqualTo_CFixedPoint\(\s*(Scope\.GetValue|[\w.]+\.ScriptValue\('[\w.-]+'\))\s*,\s*'\(CFixedPoint\)(-?\d+(?:\.\d+)?)'\s*\)$/i;
const integerTest = /^(GreaterThan|LessThan|EqualTo)_int32\(\s*FixedPointToInt\(([\w.]+\.ScriptValue\('[\w.-]+'\))\)\s*,\s*'\(int32\)(-?\d+)'\s*\)$/i;

function condition(value) {
  const body = String(value ?? '').trim().match(/^\[\s*(.*?)\s*\]$/)?.[1];
  if (!body) return null;
  const inverse = body.match(/^not\s*\(\s*(.*?)\s*\)$/i);
  return { test: inverse?.[1] ?? body, inverse: !!inverse };
}

function readFlag(test) {
  if (/^Country\.(?:Is(?:Ship)?ConstructionPaused|HasConstructionQueued)$/i.test(test)) return { key: test };
  const match = flagPredicate.exec(test);
  if (!match || (match[1].toLowerCase() === 'hasvalue') !== (match[3] !== undefined)) return null;
  return { key: match[2], value: match[3] };
}

export function previewState(flags = new Map()) {
  const choices = new Map();
  const defaults = new Map();
  const numbers = new Map();
  const characterSlots = new Set();
  function choice(key, value) {
    if (!choices.has(key)) choices.set(key, new Set());
    if (value !== undefined) choices.get(key).add(value);
  }
  function matches(key, value) {
    choice(key, value);
    if (!defaults.has(key)) defaults.set(key, value);
    return (flags.get(key) ?? defaults.get(key)) === value;
  }
  function seedCharacterSlots(root) {
    for (const [key, value] of findCharacterSlots(root, condition)) {
      characterSlots.add(key);
      defaults.set(key, value);
      choice(key, 'set');
      choice(key, 'unset');
    }
  }
  function isSlotSet(key) {
    if (!characterSlots.has(key)) return undefined;
    return (flags.get(key) ?? defaults.get(key)) === 'set';
  }
  function hasCharacter(datacontext) {
    return isSlotSet(characterContextKey(datacontext));
  }
  function compare(test) {
    const fixed = test.match(scopeValue);
    if (fixed) {
      const [, key, value] = fixed;
      const same = matches(key, value);
      numbers.set(key, flags.get(key) ?? defaults.get(key));
      return same;
    }
    const integer = test.match(integerTest);
    if (!integer) return undefined;
    const [, op, key, limit] = integer;
    const target = Number(limit);
    if (!Number.isSafeInteger(target)) return undefined;
    if (!defaults.has(key)) defaults.set(key, limit);
    for (const value of [target, target - 1, target + 1]) choice(key, String(value));
    const sample = flags.get(key) ?? defaults.get(key);
    numbers.set(key, sample);
    const n = Math.trunc(Number(sample));
    if (/^greater/i.test(op)) return n > target;
    if (/^less/i.test(op)) return n < target;
    return n === target;
  }
  function visible(value, depth, nesting = 0) {
    const rule = condition(value);
    if (!rule || depth === 0) return undefined;
    const flag = readFlag(rule.test);
    const selectedTab = rule.test.match(tab);
    let active;
    if (flag) {
      choice(flag.key, flag.value);
      active = flag.value === undefined ? flags.has(flag.key) : flags.get(flag.key) === flag.value;
    } else if (selectedTab) active = matches('InformationPanel.IsTabSelected', selectedTab[1]);
    else if (emptyList.test(rule.test)) active = true;
    else if (noItems.test(rule.test)) active = false;
    else active = isSlotSet(scopeTestKey(rule.test)) ?? compare(rule.test)
      ?? compositeCondition(rule.test, visible, flags, nesting);
    if (active === undefined) return undefined;
    return rule.inverse ? !active : active;
  }
  function textKey(expression) {
    const select = expression.match(/^SelectLocalization\((.+?),\s*'([\w.-]+)',\s*'([\w.-]+)'\s*\)$/i);
    const add = !select && expression.match(/^AddLocalizationIf\((.+?),\s*'([\w.-]+)'\s*\)$/i);
    if (!select && !add) return selectedStringKey(expression, visible);
    const [, test, success, other = ''] = select || add;
    const display = visible('[' + test + ']', 1);
    if (display !== undefined) return display ? success : other;
    return undefined;
  }
  return { choices, defaults, numbers, visible, textKey, seedCharacterSlots, hasCharacter };
}

// The common "inactive/active" pair often uses the same runtime test and
// its negation. Only prefer the inactive variant if both siblings exist.
export function inverseSiblings(children) {
  const inverse = new Set();
  for (const child of children) {
    const rule = condition(child.props.visible);
    if (rule?.inverse) inverse.add(rule.test);
  }
  return child => {
    const rule = condition(child.props.visible);
    return !!rule && !rule.inverse && inverse.has(rule.test);
  };
}
