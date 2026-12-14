import { expandGuiBlocks } from './guiBlocks.js'
import { CONTROL_KINDS, METADATA_ROOTS, NON_VISUAL_BLOCKS } from './guiKinds.js'
import { createDiagnostics } from './paradoxScript.js'
import { createValueResolver, lexicalScope } from './variables.js'

const MAX_CONTROL_DEPTH = 64
const MAX_TYPE_DEPTH = 64
const MAX_TEMPLATE_DEPTH = 48
const MAX_WORK = 100_000
const MAX_NODES = 8_000
const MAX_LINE_POINTS = 256
const AUDIO_PROPS = new Set(['clicksound', 'soundeffect', 'pointersound', 'open_sound', 'close_sound'])

const VECTOR_KEYS = new Set(`
  bezier camera_look_at camera_near_far camera_position color cursorcolor fade_from_point fade_to_point
  fontcolor format_override framesize margin mask_uv_scale maximumsize minimumsize offset position
  portrait_offset portrait_scale progress_change_to_duration_curve size spriteborder tintcolor translate_uv uv_scale
`.trim().split(/\s+/))

function isKnownKind(kind) {
  return CONTROL_KINDS.has(kind) || METADATA_ROOTS.has(kind)
}

export function traceGuiType(type, types, report, source, firstDefinition) {
  const layers = []
  const seen = new Set()
  let kind = type.toLowerCase()
  let definition = firstDefinition || types.get(kind)
  while (definition) {
    if (seen.has(definition)) {
      report('type_cycle', `Cyclic GUI type inheritance for "${type}".`, source)
      return { kind, layers: layers.reverse() }
    }
    if (layers.length >= MAX_TYPE_DEPTH) {
      report('expansion_limit', `GUI type inheritance for "${type}" is too deep.`, source)
      return { kind, layers: layers.reverse() }
    }
    seen.add(definition)
    layers.push(definition)
    const base = definition.entry.base.toLowerCase()
    if (base === kind) break // Native augmentation, such as `type button = button`.
    kind = base
    definition = types.get(kind)
  }
  if (!isKnownKind(kind)) {
    report('unknown_type', `Unknown GUI control type "${kind}".`, source)
  }
  return { kind, layers: layers.reverse() }
}

function isVector(key, block) {
  return (block.entries.length > 0 || VECTOR_KEYS.has(key) || block.prefix)
    && block.entries.every(entry => entry.kind === 'atom')
}

function readLinePoints(block, scope, { resolve, report, spend }) {
  const points = []
  for (const point of block.entries) {
    if (points.length >= MAX_LINE_POINTS) {
      report('expansion_limit', `Only the first ${MAX_LINE_POINTS} GUI line points are available in the preview.`, point)
      break
    }
    if (!spend(point)) break
    if (point.kind !== 'block' || point.entries.length !== 2 || !point.entries.every(entry => entry.kind === 'atom')) {
      report('syntax', 'Expected a pair of coordinates in the GUI line points.', point)
      return []
    }
    points.push(point.entries.map(entry => resolve(entry, scope)))
  }
  return points
}

function isAudioOverride(entry) {
  return entry.name.toLowerCase() === 'sound' && entry.value.entries.length > 0
    && entry.value.entries.every(part => part.kind === 'assignment' && AUDIO_PROPS.has(part.key.toLowerCase()))
}

function createBodyReader(templates, resolve, scopeFor, report, spend) {
  const located = new WeakMap()
  const activeTemplates = new Set()

  function getLocated(block, outerScope) {
    if (!located.has(block)) {
      const scope = scopeFor(block, outerScope)
      located.set(block, block.entries.map(entry => ({ entry, scope })))
    }
    return located.get(block)
  }

  function flatten(block, outerScope) {
    const flattened = []

    function append(body, parent) {
      for (const piece of getLocated(body, parent)) {
        const { entry, scope } = piece
        if (!spend(entry)) return
        if (entry.kind !== 'assignment' || entry.key.toLowerCase() !== 'using') {
          flattened.push(piece)
          continue
        }
        if (entry.value.kind !== 'scalar') {
          report('syntax', 'Expected a template name after "using".', entry)
          continue
        }
        const name = resolve(entry.value, scope)
        const target = templates.get(name.toLowerCase())
        if (!target) {
          report('unknown_template', `Unknown GUI template "${name}".`, entry)
        } else if (activeTemplates.has(target)) {
          report('template_cycle', `Cyclic use of GUI template "${name}".`, entry)
        } else if (activeTemplates.size >= MAX_TEMPLATE_DEPTH) {
          report('expansion_limit', 'GUI template nesting exceeded the expansion limit.', entry)
        } else {
          activeTemplates.add(target)
          append(target.entry.value, target.scope)
          activeTemplates.delete(target)
        }
      }
    }

    append(block, outerScope)
    return flattened
  }

  return flatten
}

export function expandGuiRoot(record, types, templates, { descend } = {}) {
  const { diagnostics, report } = createDiagnostics()
  const scopeCache = new WeakMap()
  const matchedOverrides = new Set()
  const activeOverrides = new Set()
  const activeNodes = new Set()
  let work = 0
  let nodes = 0
  let exhausted = false

  function spend(source) {
    if (exhausted) return false
    if (work >= MAX_WORK || nodes >= MAX_NODES) {
      exhausted = true
      report('expansion_limit', 'GUI preview exceeded the expansion limit.', source)
      return false
    }
    work += 1
    return true
  }

  function scopeFor(block, outerScope) {
    if (!scopeCache.has(block)) scopeCache.set(block, lexicalScope(block.entries, outerScope))
    return scopeCache.get(block)
  }

  const resolve = createValueResolver(report, spend)
  const flatten = createBodyReader(templates, resolve, scopeFor, report, spend)
  const blockContext = { flatten, report, spend, matchedOverrides, activeOverrides }

  function materialize(type, entry, outerScope, frames, blocked, depth, firstDefinition, parentModel) {
    if (!spend(entry)) return null
    if (activeNodes.has(entry)) {
      report('control_cycle', `Cyclic expansion of GUI control "${type}".`, entry)
      return null
    }
    if (depth >= MAX_CONTROL_DEPTH) {
      report('expansion_limit', 'GUI control nesting exceeded the expansion limit.', entry)
      return null
    }
    activeNodes.add(entry)
    nodes += 1
    const { kind, layers } = traceGuiType(type, types, report, entry, firstDefinition)
    const pieces = []
    for (const layer of layers) {
      for (const piece of flatten(layer.entry.value, layer.scope)) pieces.push(piece)
    }
    if (!firstDefinition) {
      for (const piece of flatten(entry.value, outerScope)) pieces.push(piece)
    }

    const expanded = expandGuiBlocks(pieces, frames, blocked, blockContext, entry)
    const props = new Map()
    const nested = []
    for (const piece of expanded.pieces) {
      const { entry: part, scope } = piece
      if (!spend(part)) break
      if (part.kind !== 'assignment') {
        report('syntax', 'Expected a GUI property or child control.', part)
        continue
      }
      const key = part.key.toLowerCase()
      const { value } = part
      if (key.startsWith('@')) continue
      if (value.kind === 'scalar') {
        props.set(key, resolve(value, scope))
      } else if (kind === 'line' && key === 'points') {
        props.set(key, readLinePoints(value, scope, { resolve, report, spend }))
      } else if (isVector(key, value)) {
        const vector = []
        for (const atom of value.entries) {
          if (!spend(atom)) break
          vector.push(resolve(atom, scope))
        }
        props.set(key, vector)
      } else if (!NON_VISUAL_BLOCKS.has(key)) {
        nested.push(piece)
      }
    }
    // Let a static view stop before expanding invisible branches, especially
    // templates for repeated items. Read ALL props first, including late overrides.
    const children = []
    if (!descend || descend(kind, props, depth, parentModel)) {
      for (const piece of nested) {
        if (exhausted) break
        const part = piece.entry
        const child = materialize(part.key, part, piece.scope, expanded.frames, piece.blocked, depth + 1, undefined, props.get('datamodel'))
        if (child) children.push(child)
      }
    }
    activeNodes.delete(entry)
    const name = props.get('name')
    const { file, line } = entry
    return { kind, type, name: typeof name === 'string' ? name : '', file, line, props: Object.fromEntries(props), children }
  }

  const root = materialize(record.type, record.entry, record.scope, [], new Set(), 0, record.isType ? record : undefined)
  if (!exhausted) {
    for (const override of activeOverrides) {
      if (!matchedOverrides.has(override) && !isAudioOverride(override.entry)) {
        report('unmatched_block', `Unresolved GUI block override "${override.entry.name}".`, override.entry)
      }
    }
  }
  return { root, diagnostics }
}
