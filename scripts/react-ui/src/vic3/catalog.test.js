import { describe, expect, it, vi } from 'vitest'
import { openCatalog, selectRoot } from './catalog.js'
import { makeReader } from './reading/samples.js'

function source(entries) {
  const files = new Map(Object.entries(entries).map(([path, text]) => (
    [path.toLowerCase(), { path, bytes: new TextEncoder().encode(text) }]
  )))
  return {
    list: vi.fn(async (prefix, suffix) => [...files.values()].map(file => file.path)
      .filter(path => path.toLowerCase().startsWith(prefix + '/') && path.toLowerCase().endsWith(suffix))),
    readFile: vi.fn(async path => {
      const file = files.get(path.toLowerCase())
      if (!file) return null
      return { size: file.bytes.byteLength, arrayBuffer: async () => file.bytes.buffer }
    }),
  }
}

const windowSource = name => `window = { name = ${name} size = { 120 80 } }`

async function textOf(file) {
  return new TextDecoder().decode(await file.arrayBuffer())
}

describe('Vic3 preview catalog', () => {
  it('only samples unconditional GetCustom strings and leaves other branches for review', async () => {
    const game = source({
      'gui/panel.gui': windowSource('panel'),
      'common/customizable_localization/sample.txt': `
        example = {
          text = { trigger = { is_ruler = yes } localization_key = ruler }
          text = { localization_key = common }
        }
        uncertain = { text = { trigger = { always = yes } localization_key = ruler } }
      `,
    })
    const { customKeys } = await openCatalog({ game })
    const reader = makeReader({ customKeys, strings: new Map([['ruler', 'Sovereign'], ['common', 'Visitor']]) })
    expect(reader.text("[Character.GetCustom('example')]")).toBe('Visitor')
    expect(reader.text("[Character.GetCustom('uncertain')]")).toBe("[Character.GetCustom('uncertain')]")
  })

  it('samples the unset label only for an exact pair of complementary variable checks', async () => {
    const game = source({
      'gui/panel.gui': windowSource('panel'),
      'common/customizable_localization/cards.txt': `
        card = {
          text = { trigger = { root = { has_variable = chosen } } localization_key = full }
          text = { trigger = { root = { NOT = { has_variable = chosen } } } localization_key = empty }
        }
        mixed = {
          text = { trigger = { has_variable = chosen } localization_key = full }
          text = { trigger = { NOT = { has_variable = unrelated } } localization_key = empty }
        }
      `,
    })
    const { customKeys } = await openCatalog({ game })
    const reader = makeReader({ customKeys, strings: new Map([['empty', '@one! $TAB$ Card']]) })
    expect(reader.text("[GetPlayer.GetCustom('card')]")).toBe('@one!   Card')
    expect(reader.text("[GetPlayer.GetCustom('mixed')]")).toBe("[GetPlayer.GetCustom('mixed')]")
  })

  it('mounts game, mod and explicit files with case-insensitive path replacement', async () => {
    const game = source({
      'gui/Panel.gui': windowSource('base_panel'), 'gui/untouched.gui': windowSource('base_extra'),
      'events/observatory.txt': 'observatory.1 = { title = GAME_TITLE }',
      'gfx/frame.dds': 'base frame',
    })
    const mod = source({
      'gui/panel.GUI': windowSource('mod_panel'),
      'events/Observatory.txt': 'observatory.1 = { title = MOD_TITLE gui_window = selected_panel }',
      'gfx/Frame.dds': 'mod frame',
    })
    const files = source({ 'gui/PANEL.gui': windowSource('selected_panel'), 'gfx/frame.DDS': 'explicit frame' })

    const catalog = await openCatalog({ game, mod, files })

    expect(catalog.roots).toMatchObject([
      { name: 'selected_panel', file: 'gui/PANEL.gui', overlay: true },
      { name: 'base_extra', file: 'gui/untouched.gui', overlay: false },
    ])
    expect([...catalog.definitions.keys()]).toEqual(['gui/untouched.gui', 'gui/PANEL.gui'])
    expect(catalog.events).toMatchObject([{ id: 'observatory.1', title: 'MOD_TITLE', window: 'selected_panel', overlay: true }])
    expect(catalog.expand(catalog.roots[0].id).root).toMatchObject({ name: 'selected_panel', props: { size: ['120', '80'] } })
    expect(selectRoot(catalog)).toBe(catalog.roots[0])
    expect(selectRoot(catalog, catalog.roots[1].id)).toBe(catalog.roots[1])
    expect(await textOf(await catalog.readFile('gfx/Frame.dds'))).toBe('explicit frame')
    expect(await catalog.readFile('gfx/missing.dds')).toBeNull()
    expect(game.readFile).not.toHaveBeenCalledWith('gui/Panel.gui')
    expect(mod.readFile).not.toHaveBeenCalledWith('gui/panel.GUI')
  })

  it('loads only YML from a translation pack, after the mod and before single files', async () => {
    const mod = source({
      'gui/card.gui': windowSource('original'),
      'localization/simp_chinese/initial.yml': 'l_simp_chinese:\n CARD: "Mod"',
      'gfx/card.dds': 'original',
    })
    const translation = source({
      'gui/card.gui': windowSource('replacement'),
      'gfx/card.dds': 'replacement',
      'localization/replace/simp_chinese/pack.yml': 'l_simp_chinese:\n CARD: "魔法"\n LABEL: "狮鹫"',
    })
    const files = source({ 'localization/simp_chinese/a.yml': 'l_simp_chinese:\n LABEL: "狮鹫座"' })
    const catalog = await openCatalog({ mod, translation, files })
    expect(catalog.roots[0].name).toBe('original')
    expect(await textOf(await catalog.readFile('gfx/card.dds'))).toBe('original')
    expect([...await catalog.localization('simp_chinese')]).toEqual([['CARD', '魔法'], ['LABEL', '狮鹫座']])
    expect(translation.list).toHaveBeenCalledTimes(1)
    expect(translation.list).toHaveBeenCalledWith('localization', '.yml')
    await expect(openCatalog({ mod, translation: source({}) })).rejects.toThrow('No translation files')
  })

  it('reads literal building icons from the effective building definition only', async () => {
    const game = source({
      'gui/grid.gui': `widget = { icon = { texture = "[BuildingType.GetIcon]" } }`,
      'common/buildings/agriculture.txt': 'farm = { icon = "gfx/farm.dds" }',
    })
    const mod = source({
      'common/buildings/agriculture.txt': 'farm = { icon = "gfx/red.dds" } next = { icon = "[dynamic]" }',
    })
    const { buildingIcons } = await openCatalog({ game, mod })
    expect([...buildingIcons]).toEqual([['farm', 'gfx/red.dds']])
    expect(game.readFile).not.toHaveBeenCalledWith('common/buildings/agriculture.txt')
  })

  it('applies language and layer ordering to localization independently of path sorting', async () => {
    const game = source({
      'gui/panel.gui': windowSource('event_window'),
      'localization/english/z_base_l_english.yml': 'l_english:\n SHARED: "Base"\n BASE_ONLY: "Basement"',
      'localization/depot_l_german.yml': 'l_german:\n SHARED: "Lager"',
    })
    const mod = source({
      'localization/english/a_mod_l_english.yml': 'l_english:\n SHARED: "Modded"',
      'localization/simp_chinese/zh.yml': 'l_simp_chinese:\n SHARED: "观测站"',
    })
    const files = source({
      'localization/english/A_MOD_L_ENGLISH.yml': 'l_english:\n SHARED: "Selected"',
    })

    const catalog = await openCatalog({ game, mod, files })

    expect(new Set(catalog.available)).toEqual(new Set(['english', 'german', 'simp_chinese']))
    expect(new Set(catalog.modLocales)).toEqual(new Set(['english', 'simp_chinese']))
    expect([...await catalog.localization('english')]).toEqual([['SHARED', 'Selected'], ['BASE_ONLY', 'Basement']])
    expect([...await catalog.localization('german')]).toEqual([['SHARED', 'Lager']])
    expect([...await catalog.localization('simp_chinese')]).toEqual([['SHARED', '观测站']])
    expect(mod.readFile).not.toHaveBeenCalledWith('localization/english/a_mod_l_english.yml')
  })

  it('keeps the first named type and template when separate files declare duplicates', async () => {
    const game = source({
      'gui/late.gui': 'template note { fontsize = 17 }\ntype panel = window { size = { 35 45 } }',
    })
    const mod = source({
      'gui/early.gui': `template note { fontsize = 28 }
type panel = window { size = { 70 80 } }
panel = { name = duplicate_probe using = note }`,
    })

    const catalog = await openCatalog({ game, mod })
    const instance = catalog.roots.find(root => root.name === 'duplicate_probe')

    expect(catalog.expand(instance.id).root.props).toMatchObject({ size: ['35', '45'], fontsize: '17' })
    expect(catalog.diagnostics).toMatchObject([
      { code: 'duplicate_template', file: 'gui/early.gui', line: 1 },
      { code: 'duplicate_type', file: 'gui/early.gui', line: 2 },
    ])
  })

  it('honors cancellation before script bytes are read', async () => {
    const game = source({ 'gui/panel.gui': windowSource('event_window') })
    const controller = new AbortController()
    controller.abort()

    await expect(openCatalog({ game }, controller.signal)).rejects.toMatchObject({ name: 'AbortError' })
    expect(game.readFile).not.toHaveBeenCalled()
  })
})
