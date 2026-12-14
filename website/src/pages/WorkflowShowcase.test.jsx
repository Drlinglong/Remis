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
    expect(html.match(/<code>\$CITY\$<\/code>/g)).toHaveLength(2)
    expect(html).toContain('/codex/#batch"')
    expect(html).toContain('id="batch"')
    expect(html).toContain(links.batchGuide)
    expect(html).toContain(locale === 'zh' ? links.stolenGuide : links.stolenGuideEn)
    expect(html).toContain(locale === 'zh' ? links.glossaryGuide : links.glossaryGuideEn)
    expect(html.indexOf('id="example"')).toBeLessThan(html.indexOf('id="workflows"'))
    expect(html).toContain('id="example"')
    expect(html).toContain('review-' + (locale === 'zh' ? 'zh' : 'en') + '.png')
    expect(html).toContain('harbor_l_english.yml')
    expect(html).toContain('851')
    expect(html).toContain('Claude Code')
  })
})
