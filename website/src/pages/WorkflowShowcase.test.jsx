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
    expect(hero).toContain('Gift of the Storm')
    expect(hero).toContain('风暴的馈赠')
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
    expect(html).toContain('href="#stolen"')
    expect(html).toContain('id="stolen"')
    expect(html).toContain('962')
    expect(html).toContain(locale === 'zh' ? '深空当铺' : 'Probably Stolen')
    expect(html).toContain('id="batch"')
    expect(html).toContain(links.batchGuide)
    expect(html).toContain(locale === 'zh' ? links.stolenGuide : links.stolenGuideEn)
    expect(html).toContain(locale === 'zh' ? links.glossaryGuide : links.glossaryGuideEn)
    expect(html.indexOf('id="example"')).toBeLessThan(html.indexOf('id="workflows"'))
    expect(html).toContain('id="example"')
    expect(html).toContain('review-' + (locale === 'zh' ? 'zh' : 'en') + '.png')
    expect(html).not.toContain('Port Meridian')
    expect(html).toContain('851')
    expect(html).toContain('Claude Code')
  })
})
