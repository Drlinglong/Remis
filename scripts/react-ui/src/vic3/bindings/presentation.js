const EVENT_ICON_CONTEXT = /^\[\s*Event\.GetIcon\(\s*'([a-z_]+)'\s*\)\s*\]$/i
const STATIC_CONTEXTS = new Set(['[eventwindow.getevent]', '[eventicon.getcharacter]', '[eventicon.getcountry]'])
const OPTION_MODELS = new Set(['[eventwindow.getoptions]', '[event.getoptions]'])
const HISTORICAL_CHARACTER = new Set([
  'character.ishistorical',
  'and(character.ishistorical,stringisempty(character.gethistoricalurl))',
  'and(character.ishistorical,not(stringisempty(character.gethistoricalurl)))',
])
const EVENT_PREDICATES = new Map([
  ['eventoption.ishighlightedoption', context => context.option?.highlighted === true],
  ['eventoption.isdefaultoption', context => context.option?.default === true],
  ['eventicon.isvisible', context => Boolean(context.icon)],
  ['eventicon.isportrait', context => context.icon?.kind === 'portrait'],
  ['eventicon.iscoatofarms', context => context.icon?.kind === 'flag'],
  ['eventicon.istexture', context => context.icon?.kind === 'texture'],
  ['event.hastexture', context => mediaBranch(context) === 'texture'],
  ['event.hasvideo', context => mediaBranch(context) === 'video'],
  ['indebugmode', () => false],
])

function mediaBranch({ preview, event }) {
  const { fields, dynamicMedia } = preview
  if (fields.video || (dynamicMedia && event?.media?.video?.length)) return 'video'
  if (fields.texture || (dynamicMedia && event?.media?.texture?.length)) return 'texture'
  return dynamicMedia ? 'video' : undefined
}

export function isOptionModel(value) {
  return OPTION_MODELS.has(String(value).trim().toLowerCase())
}

export function withDatacontext(node, context, report) {
  const value = node.props.datacontext
  if (typeof value !== 'string' || !value.trimStart().startsWith('[')) return context
  const source = value.trim()
  const building = source.match(/^\[GetBuildingType\('([\w.-]+)'\)\]$/i)
  if (building) {
    const buildingIcon = context.buildingIcons?.get(building[1])
    if (!buildingIcon) report(node, 'runtime-datacontext', `Building icon unavailable: ${building[1]}`)
    return { ...context, buildingIcon }
  }
  const match = EVENT_ICON_CONTEXT.exec(source)
  if (!match) {
    if (!STATIC_CONTEXTS.has(source.toLowerCase())) {
      report(node, 'runtime-datacontext', `Data context needs game state: ${source}`)
    }
    return context
  }
  const slot = match[1].toLowerCase()
  if (!Object.hasOwn(context.event?.icons ?? {}, slot)) return { ...context, icon: null }
  const iconSource = context.event.icons[slot]
  if (/\.(?:dds|png|tga|jpg|webp)$/i.test(iconSource)) {
    return { ...context, icon: { kind: 'texture', source: iconSource } }
  }
  return { ...context, icon: { kind: /^c:/i.test(iconSource) ? 'flag' : 'portrait', source: iconSource } }
}

export function isVisible(node, context, report, preferInverse = false) {
  const value = String(node.props.visible ?? 'yes').trim().toLowerCase()
  if (value === 'yes' || value === 'true' || value === '1') return true
  if (value === 'no' || value === 'false' || value === '0') return false
  const expression = /^\[\s*(.*?)\s*\]$/.exec(value)?.[1] ?? value
  const negation = /^not\s*\(\s*(.*?)\s*\)$/.exec(expression)
  const predicate = negation?.[1] ?? expression
  const staticTest = EVENT_PREDICATES.get(predicate)
  if (staticTest) return negation ? !staticTest(context) : staticTest(context)
  if (HISTORICAL_CHARACTER.has(predicate.replace(/\s/g, ''))) return Boolean(negation)
  if (predicate === 'event.isdlccontent') {
    report(node, 'runtime-visibility', `DLC badge visibility needs game data: ${node.props.visible}`)
    return Boolean(negation)
  }
  report(node, 'runtime-visibility', `Visibility needs game state: ${node.props.visible}`)
  return !preferInverse
}

export function textBindings({ preview, option }) {
  const bindings = new Map(preview.eventBindings)
  const { title, desc, flavor } = preview.fields
  const expressions = {
    'eventwindow.gettitle': title,
    'eventwindow.getdescription': desc,
    'eventwindow.getflavor': flavor,
    'event.gettitle': title,
    'event.getdescription': desc,
    'event.getdesc': desc,
    'event.getflavor': flavor,
    'eventwindow.getevent.gettitle': title,
    'eventwindow.getevent.getdescription': desc,
    'eventwindow.getevent.getflavor': flavor,
    'eventoption.gettext': option?.text,
    'eventoption.getdesc': option?.desc,
  }
  for (const [expression, value] of Object.entries(expressions)) {
    if (value !== undefined) bindings.set(expression, value)
  }
  return bindings
}

export function bindMedia(node, context, report) {
  const { props } = node
  const { preview, icon } = context
  const texture = props.texture?.toString().trim().toLowerCase()
  const video = props.video?.toString().trim().toLowerCase()
  const scope = String(props.datacontext ?? '').trim().toLowerCase()
  if (texture === '[buildingtype.geticon]' && context.buildingIcon) props.texture = context.buildingIcon
  if (texture === '[event.gettexture]' || texture === '[eventwindow.getevent.gettexture]') {
    if (preview.fields.texture !== undefined) props.texture = preview.fields.texture
  } else if (texture === '[eventicon.gettexture]' && icon?.kind === 'texture') {
    props.texture = icon.source
  }
  if (video === '[event.getvideo]' || video === '[eventwindow.getevent.getvideo]') {
    if (preview.textureOverride) {
      props.texture = preview.textureOverride
      delete props.video
      return undefined
    }
    if (preview.fields.video !== undefined) props.video = preview.fields.video
  }
  if (props.video || node.kind === 'video_icon') {
    report(node, 'runtime-video', `Video playback needs the game renderer${props.video ? `: ${props.video}` : '.'}`)
    return 'video'
  }
  if (!context.hasPortraitPlaceholder && (scope === '[eventicon.getcharacter]' || props.portrait_texture)) {
    report(node, 'runtime-portrait', `Character portrait needs the game renderer${icon?.source ? `: ${icon.source}` : '.'}`)
    return 'portrait'
  }
  if (scope === '[eventicon.getcountry]') {
    report(node, 'runtime-flag', `Flag needs game data${icon?.source ? `: ${icon.source}` : '.'}`)
    return 'flag'
  }
  if (String(props.texture ?? '').trimStart().startsWith('[')) {
    report(node, 'runtime-texture', `Texture needs game data: ${props.texture}`)
    return 'dynamic'
  }
  return undefined
}
