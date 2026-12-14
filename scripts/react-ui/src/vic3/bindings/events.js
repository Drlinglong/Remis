import { parseParadoxScript } from '../compiler/paradoxScript.js'

const EVENT_ID = /^[\w-]+\.\d+$/
const ICON_SLOTS = ['left_icon', 'right_icon', 'center_icon', 'minor_left_icon', 'minor_right_icon']

function fieldsIn(entries) {
  return new Map(entries.filter(entry => entry.kind === 'assignment').map(entry => [entry.key, entry.value]))
}

function scalar(fields, key) {
  const value = fields.get(key)
  return value?.kind === 'scalar' ? value.value : undefined
}

function blocksIn(entries, key) {
  return entries.filter(entry => entry.kind === 'assignment' && entry.key === key && entry.value.kind === 'block')
}

function readOption({ value, file, line }) {
  const fields = fieldsIn(value.entries)
  return {
    name: scalar(fields, 'name'),
    desc: scalar(fields, 'desc'),
    default: scalar(fields, 'default_option') === 'yes',
    highlighted: scalar(fields, 'highlighted_option') === 'yes',
    conditional: fields.has('trigger') || fields.has('possible'),
    dynamicName: fields.get('name')?.kind === 'block',
    file,
    line,
  }
}

function readEvent(entry, fields) {
  const images = blocksIn(entry.value.entries, 'event_image').map(({ value }) => fieldsIn(value.entries))
  const media = {
    video: images.map(image => scalar(image, 'video')).filter(Boolean),
    texture: images.map(image => scalar(image, 'texture')).filter(Boolean),
  }
  const dynamicImage = images.length > 1 || images.some(image => image.has('trigger') || (!image.has('video') && !image.has('texture')))
  const dynamicFields = ['gui_window', 'title', 'desc', 'flavor'].filter(key => fields.get(key)?.kind === 'block')
  if (dynamicImage) dynamicFields.push('event_image')
  return {
    id: entry.key,
    window: scalar(fields, 'gui_window') ?? 'event_window',
    title: scalar(fields, 'title'),
    desc: scalar(fields, 'desc'),
    flavor: scalar(fields, 'flavor'),
    options: blocksIn(entry.value.entries, 'option').map(readOption),
    video: dynamicImage ? undefined : media.video[0],
    texture: dynamicImage ? undefined : media.texture[0],
    media,
    icons: Object.fromEntries(ICON_SLOTS.filter(key => fields.has(key)).map(key => [key, scalar(fields, key) ?? ''])),
    dynamicFields,
    file: entry.file,
    line: entry.line,
  }
}

export function readEvents(files) {
  const byId = new Map()
  const diagnostics = []
  for (const file of files) {
    const parsed = parseParadoxScript(file)
    diagnostics.push(...parsed.diagnostics)
    for (const entry of parsed.entries) {
      if (entry.kind !== 'assignment' || entry.value.kind !== 'block') continue
      const fields = fieldsIn(entry.value.entries)
      if (!EVENT_ID.test(entry.key) && !scalar(fields, 'type')?.endsWith('_event')) continue
      byId.set(entry.key, readEvent(entry, fields))
    }
  }
  return { events: [...byId.values()], diagnostics }
}
