import { describe, expect, it } from 'vitest'
import { bindGui, readEvents, readLocalization } from './index.js'

function node(kind, props = {}, children = [], name = '') {
  return { kind, type: kind, name, props, children, file: 'gui/preview.gui', line: 17 }
}

describe('Vic3 event definitions', () => {
  it('selects the newer definition and keeps static values and ordered option metadata', () => {
    const { events, diagnostics } = readEvents([
      { path: 'events/a.txt', text: 'namespace = scene\nscene.1 = { title = OLD }' },
      {
        path: 'events/b.txt',
        text: `namespace = scene
scene.1 = {
  type = country_event
  gui_window = event_window_example
  title = scene.title
  desc = scene.desc
  flavor = scene.flavor
  left_icon = scope:someone
  event_image = { video = example }
  immediate = { custom_tooltip = example.invalid }
  option = { name = scene.first default_option = yes }
  option = { name = scene.second highlighted_option = yes trigger = { always = yes } }
}
scene.2 = { title = scene.fallback }`,
      },
    ])
    expect(diagnostics).toEqual([])
    expect(events).toMatchObject([
      {
        id: 'scene.1', window: 'event_window_example', title: 'scene.title', desc: 'scene.desc',
        flavor: 'scene.flavor', icons: { left_icon: 'scope:someone' }, video: 'example', file: 'events/b.txt', line: 2,
        options: [
          { name: 'scene.first', default: true, highlighted: false, conditional: false },
          { name: 'scene.second', default: false, highlighted: true, conditional: true },
        ],
      },
      { id: 'scene.2', window: 'event_window', title: 'scene.fallback' },
    ])
  })

  it('keeps conditional event text and video selection unresolved', () => {
    const { events: [event] } = readEvents([{
      path: 'events/sample.txt',
      text: `sample.1 = {
  desc = { first_valid = { triggered_desc = { desc = SAMPLE } } }
  event_image = { trigger = { always = yes } video = conditional }
  event_image = { video = fallback }
}`,
    }])
    const { root, diagnostics } = bindGui(node('window', {}, [
      node('textbox', { text: '[EventWindow.GetDescription]' }),
      node('video_icon', { visible: '[Event.HasVideo]', video: '[Event.GetVideo]' }),
    ]), { event })
    expect(root.children[0].text).toBe('[EventWindow.GetDescription]')
    expect(root.children[1]).toMatchObject({ placeholder: 'video', props: { video: '[Event.GetVideo]' } })
    expect(diagnostics.map(({ code }) => code)).toEqual(['runtime-event-image', 'runtime-event-field', 'runtime-video'])
  })
})

describe('Vic3 static localization', () => {
  it('handles a BOM, versions, trailing comments, escaped quotes, slash and line breaks', () => {
    const strings = readLocalization([
      { path: 'base.yml', text: '\uFEFFl_simp_chinese:\r\n TITLE:0 "早上"\r\n EMPTY: ""\r\n # DISABLED: "comment"' },
      { path: 'mod.yml', text: String.raw` TITLE:1 "#bold 晚上#!\n\"引号\"\\备份\q" # comment "ignored"` },
    ])
    expect([...strings]).toEqual([['TITLE', '#bold 晚上#!\n"引号"\\备份\\q'], ['EMPTY', '']])
  })

  it('resolves recursive references and keeps formatting and unavailable game expressions', () => {
    const strings = new Map([
      ['NAME', '#bold 示例#!'], ['ALIAS', '$NAME$'], ['LOOP', '$LOOP$'], ['PRICE', '¥3'],
    ])
    const { root, diagnostics } = bindGui(node('textbox', {
      raw_text: `$ALIAS$ [Localize('NAME')] [SelectLocalization([Game.GetFlag], 'X', 'Y')] $LOOP$ $VALUE|v$ $MISSING$ ${'$'}10 [Localize('PRICE')]`,
    }), { strings })
    expect(root.text).toBe('#bold 示例#! #bold 示例#! [SelectLocalization([Game.GetFlag], \'X\', \'Y\')] $LOOP$ $VALUE|v$ $MISSING$ $10 ¥3')
    expect(diagnostics.map(({ code }) => code)).toEqual([
      'runtime-expression', 'localization-recursion', 'runtime-format', 'missing-localization',
    ])
  })
})

describe('Vic3 GUI bindings', () => {
  it('shows the static option branches and preserves only the visual parts of _show states', () => {
    const list = node('flowcontainer', { datamodel: '[EventWindow.GetOptions]' }, [node('item', {}, [
      node('widget', { visible: '[EventOption.IsHighlightedOption]' }, [node('textbox', { text: '[EventOption.GetText]' })]),
      node('widget', { visible: '[Not( EventOption.IsHighlightedOption )]' }, [
        node('textbox', { text: '[EventOption.GetText]' }),
        node('icon', { visible: '[EventOption.IsDefaultOption]' }),
      ]),
    ])])
    const source = node('window', { alpha: '0', size: ['100', '200'] }, [
      node('state', { trigger_on_create: 'yes', alpha: '1' }),
      node('state', { alpha: '0.5' }, [node('modify_texture'), node('tooltipwidget')], '_show'),
      node('textbox', { raw_text: '#bold [EventWindow.GetTitle]#!' }),
      node('widget', { visible: 'no' }),
      node('button', { visible: '[InDebugMode]' }),
      node('background'), node('scrollwidget'), list,
    ])
    const settings = {
      event: { id: 'sample.1', title: 'TITLE', options: [{ name: 'A', default: true }, { name: 'B', highlighted: true }] },
      strings: new Map([['TITLE', '事件'], ['A', '默认'], ['B', '高亮']]),
    }
    const { root, diagnostics, eventFields } = bindGui(source, settings)
    expect(root.props.alpha).toBe('1')
    expect(root.children.map(child => child.kind)).toEqual(['state', 'textbox', 'background', 'scrollwidget', 'flowcontainer'])
    expect(root.children[0]).toMatchObject({ props: { alpha: '0.5' }, children: [{ kind: 'modify_texture' }] })
    expect(root.children[1].text).toBe('#bold 事件#!')
    expect(root.children[4].children).toMatchObject([
      { optionIndex: 0, children: [{ children: [{ text: '默认' }, { kind: 'icon' }] }] },
      { optionIndex: 1, children: [{ children: [{ text: '高亮' }] }] },
    ])
    expect(eventFields.options).toEqual(['默认', '高亮'])
    expect(source.props.alpha).toBe('0')
    expect(root.props.size).not.toBe(source.props.size)
    expect(diagnostics).toEqual([])
  })

  it('uses the manual image at the video location and displays actual icon slots only', () => {
    const icon = slot => node('widget', { datacontext: `[Event.GetIcon('${slot}')]`, visible: '[EventIcon.IsVisible]' }, [
      node('widget', { datacontext: '[EventIcon.GetCharacter]', visible: '[EventIcon.IsPortrait]' }),
      node('widget', { datacontext: '[EventIcon.GetCountry]', visible: '[EventIcon.IsCoatOfArms]' }),
      node('icon', { texture: '[EventIcon.GetTexture]', visible: '[EventIcon.IsTexture]' }),
    ])
    const source = node('window', {}, [
      icon('minor_left_icon'), icon('minor_right_icon'), icon('left_icon'), icon('center_icon'),
      node('icon', { texture: '[Event.GetTexture]', visible: '[Event.HasTexture]' }),
      node('video_icon', { video: '[Event.GetVideo]', visible: '[Event.HasVideo]' }, [node('modify_texture')]),
      node('textbox', { text: '[Event.GetTitle]' }),
    ])
    const { root, eventFields, diagnostics } = bindGui(source, {
      event: { video: 'example', title: 'TITLE', icons: { minor_left_icon: 'c:CHI', left_icon: 'root.ruler', center_icon: 'gfx/icon.dds' } },
      overrides: { title: '', texture: 'gfx/replacement.dds' },
    })
    expect(root.children).toMatchObject([
      { children: [{ placeholder: 'flag' }] },
      { children: [{ placeholder: 'portrait' }] },
      { children: [{ props: { texture: 'gfx/icon.dds' } }] },
      { kind: 'video_icon', props: { texture: 'gfx/replacement.dds' }, children: [{ kind: 'modify_texture' }] },
      { text: '' },
    ])
    expect(root.children[3].placeholder).toBeUndefined()
    expect(eventFields).toMatchObject({ title: '', texture: 'gfx/replacement.dds', video: 'example' })
    expect(diagnostics.map(({ code }) => code)).toEqual(['runtime-flag', 'runtime-portrait'])
  })

  it('keeps unknown visibility and removes item templates for absent and unavailable models', () => {
    const child = node('item', {}, [node('textbox', { text: '[EventOption.GetText]' })])
    const source = node('window', {}, [
      node('widget', { datamodel: '[EventWindow.GetOptions]' }, [child]),
      node('widget', { datamodel: '[Game.GetItems]', visible: '[Game.IsReady]' }, [child, node('background')]),
    ])
    const result = bindGui(source)
    expect(result.root.children[0].children).toEqual([])
    expect(result.root.children[1].children).toMatchObject([{ kind: 'background' }])
    expect(result.diagnostics.map(({ code }) => code)).toEqual(['runtime-visibility', 'runtime-datamodel'])
    const manual = bindGui(source, { overrides: { options: [''] } })
    expect(manual.root.children[0].children[0].children[0].text).toBe('')
  })

  it('caps event lists expanded by a static preview', () => {
    const source = node('widget', { datamodel: '[EventWindow.GetOptions]' }, [node('item')])
    const options = Array.from({ length: 80 }, (_, index) => `Option ${index}`)
    const result = bindGui(source, { overrides: { options } })
    expect(result.root.children).toHaveLength(64)
    expect(result.diagnostics).toMatchObject([{ code: 'option-limit' }])
  })
})
