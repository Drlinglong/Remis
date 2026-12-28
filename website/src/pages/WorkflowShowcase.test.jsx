import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { I18nContext } from '../i18n/context'
import { supportedLocales } from '../i18n/locales'
import { loadMessages } from '../i18n/messages'
import { links } from '../site'
import { HomePage } from './HomePage'
import { BatchExample } from './WorkflowShowcase'

describe('workflow discovery', () => {
  it.each(supportedLocales.map(({ code }) => [code]))('renders a complete %s example and working entry points', async locale => {
    const catalog = await loadMessages(locale)
    const t = source => catalog[source] ?? source
    const html = renderToStaticMarkup(
      <I18nContext.Provider value={{ locale, t, supportedLocales }}>
        <HomePage />
        <BatchExample />
      </I18nContext.Provider>,
    )
    expect(html).toContain('remis_event.2.f:0')
    expect(html).toContain('Lord Charles Grey')
    const hero = html.slice(html.indexOf('class="frontispiece"'), html.indexOf('class="game-index"'))
    expect(hero).toContain('/codex/"')
    expect(hero).toContain(links.releases)
    expect(hero).toContain('Wisdom of the Eternal City')
    expect(hero).toContain('永恒之城的智慧')
    expect(hero.match(/\[Root.GetCountry.GetName\]/g)).toHaveLength(2)
    expect(hero).toContain('<em>希腊火</em>')
    expect(hero).toContain('<em>Greek Fire</em>')
    const result = hero.split('class="folio-result"')[1]
    expect(result).toContain('<b>Greece</b>')
    expect(result).not.toMatch(/#r |#!|GetCountry/)
    expect(hero).toContain('class="seal"')
    expect(hero).not.toContain('thumbnail.png')
    expect(hero).not.toContain('review-')
    expect(html).toContain('id="agent"')
    expect(html.indexOf('id="agent"')).toBeGreaterThan(html.indexOf('id="example"'))
    expect(html.indexOf('id="agent"')).toBeLessThan(html.indexOf('id="workflows"'))
    expect(html).toContain(links.aventineSite)
    expect(html).toContain(links.releases)
    for (const anchor of ['incremental','review','batch','shell','archive','workshop']) {
      expect(html).toContain('/features/#' + anchor + '"')
    }
    const games = html.slice(html.indexOf('class="game-index"'), html.indexOf('id="example"'))
    expect(games.match(/<small>/g)).toHaveLength(2)
    expect(games).toContain('<span>' + (locale === 'zh' ? '深空当铺' : 'Probably Stolen') + '</span>')
    expect(html).toContain('/features/#glossary"')
    expect(html).toContain('962')
    expect(html).toContain(locale === 'zh' ? '深空当铺' : 'Probably Stolen')
    expect(html).toContain('id="batch"')
    expect(html).toContain(links.batchGuide)
    expect(html).toContain(locale === 'zh' ? links.glossaryGuide : links.glossaryGuideEn)
    expect(html.indexOf('id="example"')).toBeLessThan(html.indexOf('id="workflows"'))
    expect(html).toContain('id="example"')
    expect(html).toContain('review-' + (locale === 'zh' ? 'zh' : 'en') + '.png')
    expect(html).not.toContain('Port Meridian')
    expect(html).not.toContain('851 Probably Stolen')
    if (locale === 'zh') {
      expect(html).toContain('支持的游戏都可以')
      expect(html).toContain('《维多利亚 3》和《群星》提供社区词典')
      expect(html).toContain('《火星求生》的官方参考术语覆盖九种目标语言')
    }
    expect(html).toContain('Claude Code')
  })
})
