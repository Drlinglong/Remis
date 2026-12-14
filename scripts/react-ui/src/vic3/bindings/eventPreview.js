import { resolveText } from './text.js'

const MAX_OPTIONS = 64
const EVENT_TEXT_BINDINGS = {
  title: '[EventWindow.GetTitle]',
  desc: '[EventWindow.GetDescription]',
  flavor: '[EventWindow.GetFlavor]',
}

function sourceField(event, key, overrides, context) {
  const report = (code, message) => context.report(event, code, message)
  const settings = { strings: context.strings, bindings: context.eventBindings, report }
  if (typeof overrides[key] === 'string') return resolveText(overrides[key], settings)
  if (event?.dynamicFields?.includes(key)) {
    report('runtime-event-field', `Event ${key} selection needs game data.`)
    return EVENT_TEXT_BINDINGS[key]
  }
  const value = event?.[key]
  if (typeof value !== 'string') return undefined
  return resolveText(value, { ...settings, localized: true })
}

function previewOption(option, context, overrides, index) {
  const report = (code, message) => context.report(option?.file ? option : context.event, code, message)
  const supplied = overrides.options?.[index]
  const overridden = typeof supplied === 'string'
  const settings = { strings: context.strings, bindings: context.eventBindings, report }
  if (!overridden && option?.dynamicName) {
    report('runtime-event-option', 'Event option name selection needs game data.')
  }
  if (option?.conditional) {
    report('runtime-event-option', 'This event option has conditions. Availability is unknown in the static preview.')
  }
  const name = overridden ? supplied : option?.name
  return {
    ...option,
    text: typeof name === 'string'
      ? resolveText(name, { ...settings, localized: !overridden })
      : '[EventOption.GetText]',
    desc: typeof option?.desc === 'string' ? resolveText(option.desc, { ...settings, localized: true }) : undefined,
  }
}

export function prepareEventPreview(event, overrides, strings, report) {
  const eventBindings = new Map()
  if (event?.id) {
    eventBindings.set('event.getkey', event.id)
    eventBindings.set('eventwindow.getevent.getkey', event.id)
  }
  const context = { event, eventBindings, strings, report }
  if (event?.dynamicFields?.includes('gui_window')) {
    report(event, 'runtime-event-window', 'Event window selection needs game data.')
  }
  const dynamicMedia = event?.dynamicFields?.includes('event_image') ?? false
  const textureOverride = typeof overrides.texture === 'string' ? overrides.texture : undefined
  if (dynamicMedia && textureOverride === undefined) {
    report(event, 'runtime-event-image', 'Event image selection needs game data.')
  }
  const options = Array.isArray(overrides.options) ? overrides.options : event?.options ?? []
  if (options.length > MAX_OPTIONS) {
    report(event, 'option-limit', `Preview shows the first ${MAX_OPTIONS} of ${options.length} event options.`)
  }
  const previewOptions = options.slice(0, MAX_OPTIONS).map((_, index) => (
    previewOption(event?.options?.[index], context, overrides, index)
  ))
  const fields = Object.fromEntries(Object.keys(EVENT_TEXT_BINDINGS).map(key => (
    [key, sourceField(event, key, overrides, context)]
  )))
  return {
    options: previewOptions,
    textureOverride,
    dynamicMedia: dynamicMedia && textureOverride === undefined,
    fields: {
      ...fields,
      options: previewOptions.map(option => option.text),
      texture: textureOverride ?? event?.texture,
      video: event?.video,
    },
    eventBindings,
  }
}
