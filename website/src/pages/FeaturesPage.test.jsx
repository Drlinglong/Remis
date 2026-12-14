import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { App } from '../App'
import { I18nContext } from '../i18n/context'
import { supportedLocales } from '../i18n/locales'
import { loadMessages } from '../i18n/messages'
import { links, pageFromPath, sitePath } from '../site'

describe('feature directory', () => {
  it.each(supportedLocales.map(({ code }) => code))('publishes the feature anchors in %s', async (locale) => {
    const catalog = await loadMessages(locale)
    const t = (source) => catalog[source] ?? source
    const html = renderToStaticMarkup(
      <I18nContext.Provider value={{ locale, t, supportedLocales }}>
        <App page={pageFromPath('/Remis/features/')} />
      </I18nContext.Provider>,
    )

    expect(html).toContain('<h1>' + catalog['A CAT workbench for game mods'] + '</h1>')
    expect(html).toContain(catalog['Submit supported files with a frozen glossary to OpenAI or OpenRouter. The provider keeps running after it accepts the job and Remis saves the ID. Reopen Remis to collect and validate results before approving write-back.'])
    expect(html).toContain('href="' + sitePath('features/') + '" aria-current="page"')
    expect(html).toContain('href="' + sitePath('codex/') + '"')
    for (const id of ['incremental', 'glossary', 'review', 'batch', 'shell', 'archive', 'workshop']) {
      expect(html).toContain('href="#' + id + '"')
      expect(html).toContain('id="' + id + '"')
    }
    expect(html).toContain(locale === 'zh' ? links.stolenGuide : links.stolenGuideEn)
    expect(html).toContain(links.batchGuide)
    expect(html).toContain(locale === 'zh' ? links.archiveGuideZh : links.archiveGuideEn)
    expect(html).toContain(locale === 'zh' ? links.glossaryGuide : links.glossaryGuideEn)
  })
})
