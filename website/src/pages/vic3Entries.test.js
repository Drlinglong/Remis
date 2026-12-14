import { describe, expect, it } from 'vitest'
import { demoEvents, excerpt, opening, previewText } from './vic3Entries'

describe('the bundled Victoria 3 example', () => {
  it('pairs the opening title and description in both languages', () => {
    expect(opening.zh.title).toBe('风暴的馈赠')
    expect(opening.en.title).toBe('Gift of the Storm')
    expect(opening.zh.description).toContain('古罗马信物')
    expect(opening.en.description).toContain('ancient Roman token')
  })

  it.each(demoEvents)('keeps both file views aligned for $key', item => {
    const variables = text => text.match(/\[[^\]]+\]/g)
    const terms = text => text.match(/#r .*?#!/g)
    expect(variables(item.en.text)).toEqual(variables(item.zh.text))
    for (const { text } of [item.zh, item.en]) {
      const short = excerpt(text, item.id)
      expect(text).toContain('\\n\\n')
      expect(terms(short)).toEqual(terms(text))
      expect(terms(short)).toHaveLength(item.id === 2 ? 1 : 3)
      expect(variables(short)).toEqual(variables(text))
      expect(short.length).toBeLessThan(text.length)
    }
  })

  it('substitutes fictional names only in the simulated output', () => {
    const [talent, reforms] = demoEvents
    expect(talent.zh.text).toContain('#r [Root.GetCharacter.GetFullName]#!大人')
    expect(talent.en.text).toContain('\\"#r Lord [Root.GetCharacter.GetFullName]#!')
    const preview = previewText(talent.en.text)
    expect(preview).toContain('sent to France')
    expect(preview).toContain('"#r Lord Charles Grey#!')
    expect(preview).toContain('\n\n')
    expect(previewText(reforms.en.text)).toContain('in Greece')
    expect(talent.en.text).not.toContain('Charles Grey')
  })
})
