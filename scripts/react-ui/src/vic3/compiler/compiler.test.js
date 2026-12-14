import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { compileGui, parseParadoxScript } from './index.js'

const gui = (text, path = 'gui/fixture.gui') => ({ path, text })

function expandNamed(compiled, name, isType = false) {
  return compiled.expand(compiled.roots.find(root => root.name === name && Boolean(root.isType) === isType)?.id)
}

function* walk(node) {
  yield node
  for (const child of node.children) yield* walk(child)
}

describe('ordered Paradox script', () => {
  it('preserves source locations, repeated keys, vector tokens and quoted escapes', () => {
    const label = String.raw`label = "A#B\"C\\D\n"`
    const source = `\uFEFF# lead-in\r\nitem = { ${label} # hidden\r\n`
      + 'value = 20 value>=10 size={ @[width + 3] 80% } paint=rgb { 1 2 3 } }'
    const { entries, diagnostics } = parseParadoxScript(gui(source))

    expect(diagnostics).toEqual([])
    expect(entries[0]).toMatchObject({ kind: 'assignment', key: 'item', file: 'gui/fixture.gui', line: 2 })
    expect(entries[0].value.entries.map(({ key, operator, value }) => [key, operator, value.kind])).toEqual([
      ['label', '=', 'scalar'], ['value', '=', 'scalar'], ['value', '>=', 'scalar'],
      ['size', '=', 'block'], ['paint', '=', 'block'],
    ])
    expect(entries[0].value.entries[0].value).toMatchObject({ value: 'A#B"C\\D\\n', quoted: true })
    expect(entries[0].value.entries[3].value.entries.map(entry => entry.value)).toEqual(['@[width + 3]', '80%'])
    expect(entries[0].value.entries[4].value.prefix).toBe('rgb')
  })

  it('reports invalid structure while returning independent entries', () => {
    const { entries, diagnostics } = parseParadoxScript(gui('} broken =\n okay = {}\n another = { text = "oops'))

    expect(entries.map(entry => entry.key)).toEqual(['okay', 'another'])
    expect(diagnostics.map(({ code, line }) => [code, line])).toEqual([
      ['syntax', 1], ['syntax', 1], ['syntax', 3], ['syntax', 3],
    ])
  })
})

describe('static GUI compiler', () => {
  it('expands authored variants, preserves visual children and resolves lexically scoped variables', () => {
    const compiled = compileGui([
      gui(`@unit = 20
        Types Shared {
          TyPe Button = button { ShaderFile = "native.shader" }
          type FancyButton = Button { width = @[unit * 2] Block "skin" { Skin = plain } }
        }
        Template = BaseStyle { Size = { @unit% @[unit + 5] } Background = { Texture = x Margin = { @unit% @[unit + 5] } } }
        template Decorated { Using = basestyle Background = {} }
      `, 'gui/shared.gui'),
      gui(`@unit = 99
        FANCYBUTTON = {
          Name = primary Using = DECORATED
          blockoverride = "skin" { skin = bright }
          size = { 100% @[unit - 34] }
          state = { trigger_on_create = yes name = appear alpha = 1 start_sound = { soundeffect = music } }
          Modify_Texture = {} item = {} scrollwidget = { widget = { height = @UNIT } }
          tooltipwidget = { widget = {} }
        }
      `, 'gui/window.gui'),
    ])
    const result = expandNamed(compiled, 'primary')
    const typePreview = expandNamed(compiled, 'FancyButton', true)

    expect(compiled.diagnostics).toEqual([])
    expect(result.diagnostics).toEqual([])
    expect(result.root).toMatchObject({ kind: 'button', type: 'FANCYBUTTON', name: 'primary', file: 'gui/window.gui', line: 2 })
    expect(result.root.props).toMatchObject({ size: ['100%', '65'], width: '40', shaderfile: 'native.shader', skin: 'bright' })
    expect(result.root.children.map(node => node.kind)).toEqual(['background', 'background', 'state', 'modify_texture', 'item', 'scrollwidget'])
    expect(result.root.children[0]).toMatchObject({ file: 'gui/shared.gui', line: 6, props: { texture: 'x', margin: ['20%', '25'] } })
    expect(result.root.children[2]).toMatchObject({ props: { trigger_on_create: 'yes', alpha: '1' }, children: [] })
    expect(result.root.children[5].children[0].props.height).toBe('99')
    expect(typePreview.root.props).toMatchObject({ skin: 'plain', width: '40' })
  })

  it('applies overrides at the slot position across inheritance, nested blocks, and sibling scopes', () => {
    const compiled = compileGui([gui(`
      types Main {
        type Panel = window {
          widget = {
            textbox = { name = before }
            block "frame" {
              textbox = { name = remove }
            }
            block "blank" { textbox = { name = remove_too } }
            block "generated" { textbox = { name = old } }
            textbox = { name = after }
          }
          textbox = { block "private" { name = sibling } }
        }
        type Variant = Panel {
          blockoverride "frame" {
            block "label" { textbox = { name = draft } }
            textbox = { block "private" { name = child } blockoverride "private" { name = only_here } }
            blockoverride "generated" { textbox = { name = selected } }
          }
          blockoverride "blank" {}
        }
      }
      variant = { name = instance blockoverride "label" { textbox = { name = final } } }
    `)])
    const { root, diagnostics } = expandNamed(compiled, 'instance')

    expect(diagnostics).toEqual([])
    expect(root.children[0].children.map(child => child.name)).toEqual(['before', 'final', 'only_here', 'selected', 'after'])
    expect(root.children[1].name).toBe('sibling')
  })

  it('uses the first duplicate definition while keeping individual type declarations selectable', () => {
    const compiled = compileGui([
      gui('types Shared { type Card = widget { text = first } } template Sizing { width = 2 }'),
      gui('types Local { type CARD = widget { text = second } } template sizing { width = 4 } card = { name = selected using = sizing }', 'gui/other.gui'),
    ])

    expect(compiled.diagnostics.map(({ code }) => code)).toEqual(['duplicate_type', 'duplicate_template'])
    expect(expandNamed(compiled, 'selected').root.props).toMatchObject({ text: 'first', width: '2' })
    expect(expandNamed(compiled, 'CARD', true).root.props.text).toBe('second')
  })

  it('reports unknown constructs and preserves safe own properties and unresolved input', () => {
    const compiled = compileGui([gui(`
      window = { name = partial using = Missing blockoverride "unbound" {} size = { @unknown 20 }
        __proto__ = own mystery = {}
      }
    `)])
    const { root, diagnostics } = expandNamed(compiled, 'partial')

    expect(diagnostics.map(({ code }) => code)).toEqual(['unknown_template', 'unknown_variable', 'unknown_type', 'unmatched_block'])
    expect(root.props.size).toEqual(['@unknown', '20'])
    expect(Object.getPrototypeOf(root.props)).toBe(Object.prototype)
    expect(Object.hasOwn(root.props, '__proto__')).toBe(true)
    expect(root.children[0].kind).toBe('mystery')
    expect(compiled.expand('missing').root).toBeNull()
  })

  it('bounds parser nesting, type and template cycles, and exponential expansion', () => {
    const styles = Array.from({ length: 30 }, (_, index) => `template T${index + 1} { using = T${index} using = T${index} }`).join('\n')
    const compiled = compileGui([gui(`
      types Shared { type A = B {} type B = A {} type Recursion = widget { Recursion = {} } }
      template Cycle { using = Cycle }
      template T0 { textbox = {} }
      ${styles}
      A = { name = types using = Cycle Recursion = {} }
      window = { name = size_limit using = T30 }
    `)])

    expect(expandNamed(compiled, 'types').diagnostics.map(({ code }) => code)).toEqual(['type_cycle', 'template_cycle', 'control_cycle'])
    expect(expandNamed(compiled, 'size_limit').diagnostics).toContainEqual(expect.objectContaining({ code: 'expansion_limit' }))
    const nested = parseParadoxScript(gui(`item = ${'{'.repeat(2_000)} ${'}'.repeat(2_000)}`))
    expect(nested.diagnostics).toContainEqual(expect.objectContaining({ code: 'parse_limit' }))
  })
})

const gameGuiPath = process.env.REMIS_VIC3_GUI_SMOKE_ROOT
const replacementPath = process.env.REMIS_VIC3_GUI_SMOKE_OVERRIDE

it.skipIf(!gameGuiPath || !replacementPath)('expands installed base GUI and the optional AADG overlay', () => {
  const base = readdirSync(gameGuiPath, { recursive: true })
    .filter(path => path.endsWith('.gui')).sort()
    .map(path => gui(readFileSync(join(gameGuiPath, path), 'utf8'), path.replaceAll('\\', '/')))
  const overlay = base.map(file => file.path === 'eventwindow.gui' ? gui(readFileSync(replacementPath, 'utf8'), file.path) : file)
  expect(base.length).toBeGreaterThan(100)

  for (const [index, files] of [base, overlay].entries()) {
    const compiled = compileGui(files)
    expect(compiled.diagnostics).toEqual([])
    expect(compiled.roots.some(root => root.name === 'event_window_aadg_story')).toBe(Boolean(index))
    const windows = compiled.roots.filter(root => root.file === 'eventwindow.gui' && !root.isType)
    expect(windows.length).toBeGreaterThan(5)
    for (const { id, name } of windows) {
      const { root, diagnostics } = compiled.expand(id)
      const nodes = [...walk(root)]
      expect(root.kind).toBe('window')
      expect(nodes.some(node => node.props.raw_text?.includes('EventWindow.GetTitle'))).toBe(true)
      expect(nodes.some(node => node.kind === 'state' && node.props.trigger_on_create === 'yes' && node.props.alpha === '1')).toBe(true)
      expect(nodes.some(node => node.props.text === '[EventOption.GetText]')).toBe(true)
      expect(diagnostics.some(item => item.code === 'expansion_limit' || item.code.endsWith('_cycle'))).toBe(false)
      if (name === 'event_window_aadg_story') {
        expect(nodes.some(node => node.props.texture?.includes('aadg_sw_event_inner_frame'))).toBe(true)
        expect(nodes.some(node => node.props.mask?.includes('aadg_sw_character_banner_mask'))).toBe(true)
      } else if (name === 'event_window_1char_tabloid') {
        expect(nodes.some(node => node.type === 'character_portrait_situation_1char')).toBe(true)
        expect(nodes.some(node => node.props.texture === '[Event.GetTexture]')).toBe(false)
      }
    }
    const invalid = []
    for (const root of compiled.roots) {
      if (!compiled.expand(root.id).root) invalid.push(root.id)
    }
    expect(invalid).toEqual([])
  }
}, 30_000)
