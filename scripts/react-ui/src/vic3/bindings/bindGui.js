import { prepareEventPreview } from './eventPreview.js'
import { bindMedia, isOptionModel, isVisible, textBindings, withDatacontext } from './presentation.js'
import { resolveText } from './text.js'
import { inverseSiblings } from './previewState.js'
import { rankingVariable } from './ranking.js'

const MAX_NODES = 12_000
const MAX_DEPTH = 128
const MAX_DIAGNOSTICS = 300
const NODE_LIMIT_MESSAGE = `Preview is limited to ${MAX_NODES} nodes and ${MAX_DEPTH} levels.`
const HIDDEN_NODE_TYPES = new Set([
  'animation', 'animations', 'end_sound', 'onhide', 'onshow', 'sound', 'soundeffect',
  'start_sound', 'state', 'tooltip', 'tooltipwidget', 'tooltip_widget',
])

export function previewBranches(state, probeLists = false) {
  return (kind, props, depth, model) => {
    if (kind === 'item' && model && !isOptionModel(model)) return probeLists && !!rankingVariable(model)
    if (kind === 'state') return props.get('name') === '_show'
    if (HIDDEN_NODE_TYPES.has(kind)) return false
    const visibility = props.get('visible')
    const active = state.visible(visibility, depth)
    if (probeLists && /^\[GetVariableSystem\.(Exists|HasValue)\(/i.test(visibility)) return true
    return !/^(no|false|0)$/i.test(visibility) && active !== false
  }
}

function settleAlpha(props, children) {
  for (const child of children) {
    if (child.kind === 'state' && child.props.trigger_on_create === 'yes' && child.props.alpha !== undefined) {
      props.alpha = child.props.alpha
    }
  }
}

function diagnosticCollector(root, diagnostics) {
  const seen = new Set()
  return (source, code, message) => {
    const file = source?.file ?? root?.file ?? ''
    const line = source?.line ?? root?.line ?? 1
    if (diagnostics.length >= MAX_DIAGNOSTICS) return
    const key = JSON.stringify([file, line, code, message])
    if (seen.has(key)) return
    seen.add(key)
    diagnostics.push({ code, message, file, line })
    if (diagnostics.length === MAX_DIAGNOSTICS) {
      diagnostics.push({ code: 'diagnostic-limit', message: 'Additional preview diagnostics were omitted.', file, line })
    }
  }
}

function cloneProps(props) {
  return Object.fromEntries(Object.entries(props).map(([key, value]) => [key, Array.isArray(value) ? [...value] : value]))
}

function bindNodeText(node, context, report) {
  const { raw_text: raw, text } = node.props
  const value = typeof raw === 'string' ? raw : text
  if (typeof value !== 'string') return undefined
  return resolveText(value, {
    strings: context.strings,
    textKey: context.textKey,
    bindings: textBindings(context),
    report: (code, message) => report(node, code, message),
    localized: typeof raw !== 'string' || context.strings.has(value),
  })
}

function bindChildren(node, context, options, depth) {
  const result = []
  const model = node.sampleList ? null : node.props.datamodel
  const preferInverse = inverseSiblings(node.children)
  const useOptions = isOptionModel(model)
  if (model && !useOptions) options.report(node, 'runtime-datamodel', `Data model needs game state: ${model}`)
  for (const child of node.children) {
    if (options.remaining <= 0) {
      options.limitReached = true
      break
    }
    if (child.kind === 'item' && model) {
      if (useOptions) {
        for (const [index, option] of context.preview.options.entries()) {
          if (options.remaining <= 0) {
            options.limitReached = true
            break
          }
          const bound = bindNode(child, { ...context, option }, options, depth)
          if (bound) result.push({ ...bound, optionIndex: index })
        }
      }
      continue
    }
    const bound = bindNode(child, context, options, depth, preferInverse(child))
    if (bound) result.push(bound)
  }
  return result
}

function previewState(node, context, options, depth) {
  if ((node.name ?? node.props.name) !== '_show') return null
  const children = node.children.filter(child => child.kind === 'modify_texture')
  return { ...node, props: cloneProps(node.props), children: bindChildren({ ...node, children }, context, options, depth + 1) }
}

function bindNode(source, inherited, options, depth, preferInverse = false) {
  const { report } = options
  if (options.remaining <= 0 || depth >= MAX_DEPTH) {
    options.limitReached = true
    return null
  }
  options.remaining -= 1
  if (source.kind === 'state') return previewState(source, inherited, options, depth)
  if (HIDDEN_NODE_TYPES.has(source.kind)) return null
  if (depth > 0 && options.state?.hasCharacter?.(source.props.datacontext) === false) return null
  const context = withDatacontext(source, inherited, report)
  const shown = options.state?.visible(source.props.visible, depth)
  if (!(shown ?? isVisible(source, context, report, preferInverse))) return null
  const node = { ...source, props: cloneProps(source.props) }
  settleAlpha(node.props, source.children)
  const placeholder = bindMedia(node, context, report)
  if (placeholder) node.placeholder = placeholder
  const text = bindNodeText(node, context, report)
  if (text !== undefined) node.text = text
  const childContext = placeholder === 'portrait' ? { ...context, hasPortraitPlaceholder: true } : context
  node.children = bindChildren(node, childContext, options, depth + 1)
  if (String(node.props.value ?? '').trimStart().startsWith('[')) {
    report(node, 'runtime-value', `Value needs game state: ${node.props.value}`)
  }
  return node
}

export function bindGui(root, { event = null, strings = new Map(), overrides = {}, state, buildingIcons } = {}) {
  state?.seedCharacterSlots?.(root)
  const diagnostics = []
  const report = diagnosticCollector(root, diagnostics)
  const preview = prepareEventPreview(event, overrides ?? {}, strings, report)
  const context = { strings, event, preview, buildingIcons, icon: null, option: null, textKey: state?.textKey }
  const options = { remaining: MAX_NODES, report, state }
  const bound = root ? bindNode(root, context, options, 0) : null
  if (options.limitReached) report(root, 'node-limit', NODE_LIMIT_MESSAGE)
  return { root: bound, diagnostics, eventFields: preview.fields }
}
