import { sampleFlagToken } from './sampleCountries.js';

// Display-only. Keep each input lexeme intact in the editor and in every save/API path.
const examples = {
  zh: {
    country: ['英国', '法国', '奥地利', '普鲁士', '西班牙', '巴西'],
    adjective: ['英国', '法国', '奥地利', '普鲁士', '西班牙', '巴西'],
    city: ['伦敦', '巴黎', '维也纳', '柏林', '马德里', '里约热内卢'],
    state: ['大伦敦', '法兰西岛', '下奥地利', '勃兰登堡', '卡斯蒂利亚', '里约热内卢'],
    title: ['国王', '女王', '总督', '大臣', '首相', '公爵'],
    first: ['乔治', '路易丝', '弗朗茨', '奥托', '玛丽亚', '佩德罗'],
    last: ['温莎', '杜邦', '韦伯', '施密特', '加西亚', '席尔瓦'],
    full: ['乔治五世', '路易丝·杜邦', '弗朗茨·韦伯', '奥托·施密特', '玛丽亚·加西亚', '佩德罗·席尔瓦'],
    subject: ['他', '她'], possessive: ['他', '她'], object: ['他', '她'],
    law: ['普选制', '自由贸易'], group: ['知识分子', '实业家'], market: ['英国市场', '法国市场'],
    culture: ['英格兰', '法兰西'], party: ['自由党', '保守党'], goods: ['茶叶', '煤炭'],
    company: ['东印度公司', '苏伊士运河公司'], value: ['25', '40', '65'], comparator: ['大于'],
  },
  en: {
    country: ['Britain', 'France', 'Austria', 'Prussia', 'Spain', 'Brazil'],
    adjective: ['British', 'French', 'Austrian', 'Prussian', 'Spanish', 'Brazilian'],
    city: ['London', 'Paris', 'Vienna', 'Berlin', 'Madrid', 'Rio de Janeiro'],
    state: ['Greater London', 'Île-de-France', 'Lower Austria', 'Brandenburg', 'Castile', 'Rio de Janeiro'],
    title: ['King', 'Queen', 'Governor', 'Minister', 'Prime Minister', 'Duke'],
    first: ['George', 'Louise', 'Franz', 'Otto', 'Maria', 'Pedro'],
    last: ['Windsor', 'Dupont', 'Weber', 'Schmidt', 'García', 'Silva'],
    full: ['George V', 'Louise Dupont', 'Franz Weber', 'Otto Schmidt', 'Maria García', 'Pedro Silva'],
    subject: ['he', 'she'], possessive: ['his', 'her'], object: ['him', 'her'],
    law: ['Universal Suffrage', 'Free Trade'], group: ['Intelligentsia', 'Industrialists'],
    market: ['British Market', 'French Market'], culture: ['English', 'French'], party: ['Liberal Party', 'Conservative Party'],
    goods: ['Tea', 'Coal'], company: ['East India Company', 'Suez Canal Company'], value: ['25', '40', '65'],
    comparator: ['greater than'],
  },
};

const personFields = new Map([
  ['getfullname', 'full'], ['getfirstname', 'first'], ['getlastname', 'last'],
  ['getprimaryroletitle', 'title'], ['gettitle', 'title'], ['getfullnamewithtitle', 'titled'],
  ['getshehe', 'subject'], ['getherhis', 'possessive'], ['getherhim', 'object'],
]);

function normalizedPath(body) {
  return body.replace(/\|[^|]*$/, '').replace(/'[^']*'|"[^"]*"|\s+/g, s => s.trim() ? s : '')
    .replace(/\.sC\(/i, '.sCountry(').replace(/(?:NoFormatting|NoFlag|NoIcon)$/i, '');
}

function simpleField(clean) {
  const simple = clean.match(/^(?:变量(\d+)(?:的)?)?(国家名|头衔|人物名|人名|城市名|地名)(\d+)?$/);
  if (simple) {
    const field = { 国家名: 'country', 头衔: 'title', 人物名: 'full', 人名: 'full', 城市名: 'city', 地名: 'city' }[simple[2]];
    const index = simple[1] || simple[3] || (field === 'city' ? '2' : '1');
    if (!Number.isSafeInteger(Number(index))) return null;
    return { field, owner: index, slot: Math.max(0, Number(index) - 1) };
  }
  return null;
}

function nameField(scope, owner) {
  if (/country$|^getplayer$/.test(scope)) return { field: 'country', owner };
  if (/ruler$|character$|heir$/.test(scope)) return { field: 'full', owner };
  if (/state$|capital$|stateregion$/.test(scope)) return { field: 'state', owner: owner.replace(/\.GetCapital$/i, '') };
  if (/interestgroup$|^ig$/.test(scope)) return { field: 'group', owner };
  const field = scope.match(/(law|market|culture|party|goods|company)$/)?.[1];
  return field ? { field, owner } : null;
}

const dollarTypes = new Map([
  ['COUNTRY', 'country'], ['COUNTRY_NAME', 'country'], ['STATE', 'state'], ['STATE_NAME', 'state'],
  ['CHARACTER', 'full'], ['CHARACTER_NAME', 'full'], ['CITY', 'city'], ['CITY_NAME', 'city'],
  ['VALUE', 'value'], ['NUM', 'value'], ['AMOUNT', 'value'], ['COUNT', 'value'], ['COMPARATOR', 'comparator'],
]);

function dollarField(body) {
  const owner = body.split('|')[0];
  const key = owner.replace(/^(?:SOURCE|TARGET|OTHER|FIRST|SECOND)_/, '').replace(/_?\d+$/, '');
  return dollarTypes.has(key) ? { owner, field: dollarTypes.get(key) } : null;
}

function identify(body) {
  const path = normalizedPath(body);
  if (/\.ScriptValue\('[\w.-]+'\)$/i.test(path)) return { field: 'value', owner: path };
  if (/^JournalEntry\.GetCurrentBar(?:Progress|Value)\(/i.test(path)) return { field: 'value', owner: path };
  const split = path.lastIndexOf('.');
  if (split < 0) return simpleField(path);
  let owner = path.slice(0, split);
  const field = path.slice(split + 1).toLowerCase();
  if (personFields.has(field)) return { field: personFields.get(field), owner };
  const pronoun = field.match(/^getcustom\('(getshehe|getherhis|getherhim)aadg'\)$/);
  if (pronoun) return { field: personFields.get(pronoun[1]), owner };
  const scope = owner.toLowerCase().split('.').at(-1).split('(')[0];
  if (field === 'getflagtexticon' && /country$|^getplayer$/.test(scope)) return { field: 'flag', owner };
  if (field === 'getcityhubname' || (field === 'getname' && /city$/.test(scope))) {
    owner = owner.replace(/\.GetCapital$/i, '');
    return { field: 'city', owner };
  }
  if (field === 'getadjective' && /country$|^getplayer$/.test(scope)) return { field: 'adjective', owner };
  if (field === 'getvalue' || field === 'getpopulation') return { field: 'value', owner };
  return field === 'getname' ? nameField(scope, owner) : null;
}

function groupOf(field) {
  if (['country', 'adjective', 'city', 'state', 'flag'].includes(field)) return 'place';
  if (['title', 'first', 'last', 'full', 'titled', 'subject', 'possessive', 'object'].includes(field)) return 'person';
  return field;
}

// Brackets in a quoted argument or in a nested data function belong to the same token.
export function splitVariables(input) {
  const text = String(input ?? '');
  const result = [];
  let start = 0;
  for (let i = 0; i < text.length; i++) {
    if (text[i] === '\\') { i++; continue; }
    if (text[i] !== '[' && text[i] !== '$') continue;
    const open = i;
    if (text[i] === '$') {
      const match = text.slice(i, i + 260).match(/^\$[\w.:'-]+(?:\|[^$\s]*)?\$/u);
      if (!match) continue;
      i += match[0].length - 1;
    } else {
      let depth = 1;
      let quote = '';
      while (++i < text.length) {
        const c = text[i];
        if (c === '\n') break;
        if (c === '\\') { i++; continue; }
        if (quote) { if (c === quote) quote = ''; continue; }
        if (c === '"' || c === "'") quote = c;
        if (c === '[') depth++;
        if (c === ']' && --depth === 0) break;
      }
      if (depth || i === open + 1) continue;
    }
    if (open > start) result.push({ text: text.slice(start, open) });
    const raw = text.slice(open, i + 1);
    result.push({ raw, text: raw });
    start = i + 1;
  }
  if (start < text.length) result.push({ text: text.slice(start) });
  return result;
}

// These display values describe one example HUD. The original expression
// remains available for review and for the user's own sample override.
const hudValues = new Map([
  ['Country.CalcUsedConstruction', '25'], ['Country.CalcBaseConstructionSpeed', '40'],
  ["GetGlobalVariable('year_gvar').GetValue", '1836'], ["GetGlobalVariable('month_gvar').GetValue", '1'],
  ['Country.GetShipConstructionUsage', '5'], ['Country.GetShipConstruction', '10'],
  ['Country.GetCompanyThroughputBonusFormatted', '+10%'],
  ['Country.GetCompanyConstructionEfficiencyBonusFormatted', '+15%'],
  ['Country.GetUsedFreeCharters', '1'], ['GetPlayer.GetNumCompanies', '2'], ['GetPlayer.GetMaxNumCompanies', '4'],
  ["Country.GetModifier.GetNonFormattedValueWithBreakdownAndNoDecimalsFor('country_free_charters_add')", '3'],
]);

function panelValue(body, pool, numbers) {
  const key = body.split('|')[0];
  if (key === 'Character.GetPopularity') return body.includes('+') ? '+25' : '25';
  const date = key.match(/^TimeKeeper\.GetCurrentDate\.Format\('([ymd年月日\s./-]+)'\)$/);
  if (date) return date[1].replace(/[ymd]/g, token => token === 'y' ? '1836' : '1');
  if (key === 'TimeKeeper.GetCurrentDate.GetString') return pool === examples.zh ? '1836年1月1日' : '1 January 1836';
  if (key === 'TimeKeeper.GetDayOfWeek') return pool === examples.zh ? '星期五' : 'Friday';
  if (/^Country\.GetNumInactiveAndNonShown(?:Government|Private)ConstructionQueueElements$/.test(key)) return '0';
  return numbers?.get(key) ?? hudValues.get(key);
}

function lookup(raw, strings, pool, customKeys, numbers) {
  const body = raw.slice(1, -1);
  const hud = raw.startsWith('[') && panelValue(body, pool, numbers);
  if (hud) return hud;
  if (body === 'LabelingHelper.GetLabelForPopularityCFixedPoint(Character.GetPopularity)') {
    return strings?.get('POPULARITY_LIKED') ?? (pool === examples.zh ? '喜爱' : 'Liked');
  }
  if (body === 'concept_convoys' && !strings?.has(body)) return pool === examples.zh ? '运输船' : 'Convoys';
  if (/^GetDataModelSize\(.+\)(?:\|[\w+-]+)?$/i.test(body)) return '0';
  const definition = body.match(/^Get(?:LawType|Ideology|Culture|BuildingType|StaticModifier|GeographicRegion|PopType)\(\s*'([\w.-]+)'\s*\)\.Get(Name|Desc)(?:NoFormatting)?(?:\|[\w+-]+)?$/i);
  if (definition) return strings?.get(definition[1] + (definition[2].toLowerCase() === 'desc' ? '_desc' : ''));
  const variant = body.match(/^GetInterestGroupVariant\(\s*'([\w.-]+)',\s*GetPlayer\s*\)\.GetName(?:WithCountryVariant|NoFormatting)?$/i);
  if (variant) return strings?.get(variant[1]);
  const custom = body.match(/\.GetCustom\(\s*'([\w.-]+)'\s*\)(?:\|[\w+-]+)?$/i);
  if (custom) {
    const candidates = customKeys?.get(custom[1]);
    const key = candidates?.find(k => strings?.has(k));
    if (key) return strings.get(key).replace(/\$TAB\$/g, ' ');
  }
  if (/^SelectLocalization\(.+,\s*'EVENT_WINDOW_SUBTITLE'\s*\)$/i.test(body)) {
    return strings?.get('EVENT_WINDOW_SUBTITLE')?.replace(/\[EventWindow\.AccessEvent\.GetState\.GetName\]/gi,
      strings.get('STATE_HOME_COUNTIES') ?? pool.state[0]);
  }
  if (raw.startsWith('$') || /^(?:concept|glossary)_/i.test(body)) return strings?.get(body.split('|')[0]);
  const concept = body.match(/^(?:Concept|Glossary)\(\s*'([\w.-]+)'\s*,\s*'([^']+)'\s*\)$/i);
  if (concept) {
    const [, base, label] = concept;
    if (!label.startsWith('$')) return label;
    const reference = label.slice(1, -1).split('|')[0];
    const fallback = reference === base + 's' ? strings?.get(base) : undefined;
    return strings?.get(reference) ?? fallback;
  }
  return undefined;
}

// Ignore spelling variants that affect decoration, but never merge two
// different script scopes. Exact tokens still drive the parity checks.
function sampleKey(raw, spec) {
  if (!spec) return raw;
  if (raw.startsWith('$')) return '$' + spec.owner + '$';
  return '[' + normalizedPath(raw.slice(1, -1)) + ']';
}

function exampleValue(field, body, pick, zh) {
  if (field === 'titled') return [pick('title'), pick('full')].join(zh ? '' : ' ');
  const value = pick(field);
  if (field !== 'value') return value;
  const style = body.split('|').at(1) ?? '';
  return (style.includes('+') ? '+' : '') + value + (style.includes('%') ? '%' : '');
}

export function makeReader({ language = 'zh', values = {}, strings, customKeys, numbers, flagIcons = false } = {}) {
  const zh = /^(?:l_)?(?:zh|simp_chinese)/i.test(language);
  const pool = zh ? examples.zh : examples.en;
  const groups = new Map();
  const variables = new Map();
  function sample(raw, character) {
    const scoped = character && /^\[Character\./i.test(raw);
    const reference = scoped ? raw.replace(/^\[Character\./i, () => '[' + character.name + '.GetCharacter.') : raw;
    if (variables.has(reference)) return variables.get(reference);
    const body = raw.slice(1, -1);
    const spec = raw.startsWith('$') ? dollarField(body) : identify(body);
    const field = spec?.field;
    const group = groupOf(field);
    if (!groups.has(group)) groups.set(group, new Map());
    const owners = groups.get(group);
    const owner = spec?.owner;
    if (!owners.has(owner)) owners.set(owner, spec?.slot ?? owners.size);
    const slot = scoped && group === 'person' ? character.index : owners.get(owner);
    const pick = key => {
      const available = pool[key];
      if (!available) return undefined;
      const suffix = slot >= available.length && !['subject', 'object', 'possessive'].includes(key) ? ' ' + (slot + 1) : '';
      return available[slot % available.length] + suffix;
    };
    const local = field === 'flag' ? (flagIcons ? sampleFlagToken([0, 1, 4, 5, 6, 13][slot % 6]) : pick('country'))
      : lookup(raw, strings, pool, customKeys, numbers);
    const auto = local?.trim() && local.length <= 4096 ? local : exampleValue(field, body, pick, zh);
    const key = sampleKey(reference, spec);
    const custom = Object.hasOwn(values, key) && typeof values[key] === 'string';
    const part = { raw, key, text: custom ? values[key] : (auto ?? raw), custom, auto, group, slot, field };
    variables.set(reference, part);
    return part;
  }
  function parts(text, character) {
    // The tag's argument identifies a tooltip, not a word of the sentence.
    // Keep its exact lexemes in splitVariables for the separate parity check.
    const visible = String(text ?? '').replace(/#((?:[\w_+-]+;)*)tooltip:[^\s#]+[ \t]/gi, '#$1tooltip ');
    return splitVariables(visible).map(part => part.raw ? sample(part.raw, character) : part);
  }
  return { variables, parts, text: input => parts(input).map(p => p.text).join('') };
}

export function variableDelta(source, target) {
  const diff = new Map();
  for (const [input, direction] of [[source, -1], [target, 1]]) {
    for (const { raw } of splitVariables(input)) {
      if (raw) diff.set(raw, (diff.get(raw) || 0) + direction);
    }
  }
  return Array.from(diff).filter(([, n]) => n !== 0);
}
