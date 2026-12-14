const MAX_SLOT_DEPTH = 64
const MAX_PASSES = 12

function addOverride(table, piece) {
  const name = piece.entry.name.toLowerCase()
  const list = table.get(name)
  if (list) list.push(piece)
  else table.set(name, [piece])
}

function sameOverrides(first, second) {
  if (first.size !== second.size) return false
  for (const [key, previous] of first) {
    const next = second.get(key)
    if (!next || previous.length !== next.length) return false
    if (previous.some((piece, index) => piece !== next[index])) return false
  }
  return true
}

function findOverride(name, frames, blocked, matched, spend) {
  let replacement
  // An override supplied by the owner of a composite control can supersede a
  // default override in an inherited child. Within one node, later layers win.
  for (const frame of frames) {
    const candidates = frame.get(name)
    if (!candidates) continue
    let winner
    for (const candidate of candidates) {
      if (!spend(candidate.entry)) return replacement
      if (blocked.has(candidate.entry)) continue
      matched.add(candidate)
      winner = candidate
    }
    replacement ||= winner
  }
  return replacement
}

export function expandGuiBlocks(pieces, inheritedFrames, inheritedBlocked, context, source) {
  const { flatten, report, spend, matchedOverrides, activeOverrides } = context
  const direct = new Map()
  for (const piece of pieces) {
    if (piece.entry.keyword === 'blockoverride') addOverride(direct, piece)
  }

  function runPass(previous) {
    const frames = [...inheritedFrames, previous]
    const discovered = new Map()
    const matched = new Set()
    const expanded = []

    function visit(fragment, blocked, depth) {
      for (const piece of fragment) {
        const { entry, scope } = piece
        if (!spend(entry)) return
        if (entry.keyword === 'blockoverride') {
          addOverride(discovered, piece)
        } else if (entry.keyword === 'block') {
          if (depth >= MAX_SLOT_DEPTH) {
            report('expansion_limit', 'GUI block nesting exceeded the expansion limit.', entry)
            continue
          }
          const chosen = findOverride(entry.name.toLowerCase(), frames, blocked, matched, spend)
          if (chosen) {
            const replacementBlocked = new Set(blocked)
            replacementBlocked.add(chosen.entry)
            visit(flatten(chosen.entry.value, chosen.scope), replacementBlocked, depth + 1)
          } else {
            visit(flatten(entry.value, scope), blocked, depth + 1)
          }
        } else {
          expanded.push({ ...piece, blocked })
        }
      }
    }

    visit(pieces, inheritedBlocked, 0)
    return { frames, discovered, matched, expanded }
  }

  // An applied block can itself declare overrides for a sibling block or a
  // descendant control. Discover those declarations before expanding children.
  let previous = direct
  for (let pass = 0; pass < MAX_PASSES; pass += 1) {
    const { frames, discovered, matched, expanded } = runPass(previous)
    if (sameOverrides(previous, discovered) || pass === MAX_PASSES - 1 || !spend(source)) {
      if (pass === MAX_PASSES - 1 && !sameOverrides(previous, discovered)) {
        report('block_cycle', 'GUI block overrides did not settle.', source)
      }
      for (const overrides of discovered.values()) {
        for (const override of overrides) activeOverrides.add(override)
      }
      for (const override of matched) matchedOverrides.add(override)
      return { pieces: expanded, frames }
    }
    previous = discovered
  }
}
