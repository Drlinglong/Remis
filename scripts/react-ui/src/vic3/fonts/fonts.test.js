import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FONT_CONFIG, readFontConfig } from './config.js'
import { loadFonts } from './index.js'

const CONFIG = `fontfiles = {
  name = opensans-plain
  group = { languages = { l_english } files = { "fonts/Open/English.ttf" "fonts/Open/Fallback.ttf" } }
  group = { languages = { l_simp_chinese } files = { "fonts/Open/Chinese.otf" "fonts/Open/English.ttf" } }
}
fontfiles = {
  name = opensans-heavy
  group = { languages = { l_english } files = { "fonts/Open/EnglishBold.ttf" } }
  group = { languages = { l_simp_chinese } files = { "fonts/Open/ChineseBold.otf" } }
}
fontfiles = {
  name = fancy
  group = { files = { "fonts/../outside.ttf" "https://example.test/font.ttf" "fonts/Title.ttf" } }
}
font = {
  name = OpenSans
  fontstyle = { style = regular fontfiles = opensans-plain }
  fontstyle = { style = bold fontfiles = opensans-heavy }
}
font = { name = Fancy fontstyle = { style = regular fontfiles = fancy } }`

function previewRoot(text, font) {
  return { text, props: { font }, children: [] }
}

function fakeFile(size = 10) {
  return { size, text: async () => CONFIG, arrayBuffer: vi.fn(async () => new ArrayBuffer(10)) }
}

function fixtureReader(files = {}) {
  return vi.fn(async name => name === FONT_CONFIG ? fakeFile() : files[name] ?? null)
}

describe('Vic3 language font configuration', () => {
  it('preserves order, selects the requested group and filters paths outside the font directory', () => {
    const chinese = readFontConfig(CONFIG, 'simp_chinese')
    expect(chinese.diagnostics).toEqual([])
    expect(chinese.families.get('opensans').get('regular')).toEqual(['fonts/Open/Chinese.otf', 'fonts/Open/English.ttf'])
    expect(chinese.families.get('fancy').get('regular')).toEqual(['fonts/Title.ttf'])
    const english = readFontConfig(CONFIG, 'l_english')
    expect(english.families.get('opensans').get('bold')).toEqual(['fonts/Open/EnglishBold.ttf'])
    const unknown = readFontConfig(CONFIG, 'unexpected')
    expect(unknown.families.get('opensans').get('regular')[0]).toBe('fonts/Open/English.ttf')
  })
})

describe('Vic3 preview-specific fonts', () => {
  let fontSet
  let originalFonts

  beforeEach(() => {
    originalFonts = Object.getOwnPropertyDescriptor(document, 'fonts')
    fontSet = { add: vi.fn(), delete: vi.fn() }
    Object.defineProperty(document, 'fonts', { configurable: true, value: fontSet })
    vi.stubGlobal('FontFace', class FakeFontFace {
      constructor(family, source, descriptors) {
        Object.assign(this, { family, source, descriptors })
      }

      async load() {
        return this
      }
    })
  })

  afterEach(() => {
    if (originalFonts) Object.defineProperty(document, 'fonts', originalFonts)
    else delete document.fonts
    vi.unstubAllGlobals()
  })

  it('loads only visible families and used variants with separate names per preview', async () => {
    const readFile = fixtureReader({
      'fonts/Open/Chinese.otf': fakeFile(), 'fonts/Open/ChineseBold.otf': fakeFile(), 'fonts/Open/English.ttf': fakeFile(),
    })
    const root = previewRoot('#bold 事件#!', 'OpenSans')
    const result = await loadFonts(readFile, 'simp_chinese', root)
    const firstPreview = fontSet.add.mock.calls.map(([face]) => face)
    expect(result.diagnostics).toEqual([])
    expect(readFile.mock.calls.flat()).toEqual([
      FONT_CONFIG, 'fonts/Open/Chinese.otf', 'fonts/Open/English.ttf', 'fonts/Open/ChineseBold.otf',
    ])
    expect(firstPreview.map(({ descriptors }) => descriptors.weight)).toEqual(['400', '400', '700'])
    expect(firstPreview[2].family).toBe(firstPreview[0].family)
    expect(result.family('OpenSans')).toBe(`"${firstPreview[0].family}","${firstPreview[1].family}",sans-serif`)
    expect(result.family('Fancy')).toBe('serif')
    const second = await loadFonts(readFile, 'english', previewRoot('Event', 'OpenSans'))
    expect(second.family('OpenSans')).not.toContain(firstPreview[0].family)
    result.dispose()
    result.dispose()
    expect(fontSet.delete.mock.calls.flat()).toEqual(firstPreview)
    expect(result.family('OpenSans')).toBe('sans-serif')
    second.dispose()
  })

  it('tries declared fallbacks and avoids reading oversized font buffers', async () => {
    const oversized = fakeFile(20 * 1024 * 1024)
    const readFile = fixtureReader({ 'fonts/Open/English.ttf': oversized, 'fonts/Open/Fallback.ttf': fakeFile() })
    const result = await loadFonts(readFile, 'english', previewRoot('Event', 'OpenSans'))
    expect(result.family('OpenSans')).toMatch(/^"RemisVic3-/)
    expect(oversized.arrayBuffer).not.toHaveBeenCalled()
    expect(result.diagnostics).toMatchObject([{ code: 'font-limit', file: 'fonts/Open/English.ttf', line: 1 }])
    result.dispose()
  })

  it('uses system fonts when local font configuration or browser support is unavailable', async () => {
    const result = await loadFonts(async () => null, 'english', previewRoot('Event', 'Fancy'))
    expect(result.family('Fancy')).toBe('serif')
    expect(result.diagnostics).toMatchObject([{ code: 'font-config' }])
    expect(fontSet.add).not.toHaveBeenCalled()
    expect(() => result.dispose()).not.toThrow()
    vi.stubGlobal('FontFace', undefined)
    const noRuntime = await loadFonts(fixtureReader(), 'english', previewRoot('Event', 'OpenSans'))
    expect(noRuntime.family('OpenSans')).toBe('sans-serif')
    expect(noRuntime.diagnostics).toMatchObject([{ code: 'font-runtime' }])
  })
})
