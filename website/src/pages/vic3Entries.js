import source from '../../../assets/release_demo_content/demos/Test_Project_Remis_Vic3/localization/simp_chinese/remis_demo_l_simp_chinese.yml?raw'
import translation from '../../../assets/release_demo_content/translations/en-Test_Project_Remis_Vic3/localization/english/remis_demo_l_english.yml?raw'

// Read paired entries from the bundled files. Keep the literal escapes in the file view.
function entry(file, key) {
  const line = file.split(/\r?\n/).map(s => s.trim()).find(s => s.startsWith(key + ':0 "'))
  if (!line?.endsWith('"')) throw new Error('Missing Victoria 3 demo entry: ' + key)
  return line.slice(key.length + 4, -1)
}

function event(id) {
  const key = 'remis_event.' + id
  const pair = file => ({ title: entry(file, key + '.t'), text: entry(file, key + '.f') })
  return { id, key: key + '.f', zh: pair(source), en: pair(translation) }
}

// A compact adaptation of event 5. Follow the demo glossary for 蕾姆丝 → Remis.
export const opening = {
  zh: '在蕾姆丝的建议下，[Root.GetCountry.GetName]的军队已装备#r 希腊火#!。',
  en: 'At Remis’s suggestion, [Root.GetCountry.GetName] has armed its troops with #r Greek Fire#!.',
}

export const demoEvents = [event(2), event(5)]

export function excerpt(text, id) {
  if (id === 2) return '…' + text.split('\\n\\n').at(-1)
  // Keep all three tagged terms in the shorter view of the reforms event.
  const secondEnd = text.indexOf('#!', text.indexOf('#!') + 2) + 2
  const thirdStart = text.lastIndexOf('#r ')
  return text.slice(0, secondEnd) + ' … ' + text.slice(thirdStart)
}

// This is an illustration of the two demo events, not a game interpreter.
export function previewText(text) {
  return text.replaceAll("[SCOPE.sCountry('rival_country').GetName]", 'France')
    .replaceAll('[Root.GetCountry.GetName]', 'Greece')
    .replaceAll('[Root.GetCharacter.GetFullName]', 'Charles Grey')
    .replaceAll('\\n', '\n').replaceAll('\\"', '"')
}
