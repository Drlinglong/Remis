import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { App } from '../App'
import { I18nContext } from './context'
import { supportedLocales } from './locales'
import { loadMessages } from './messages'
import { pageMetadata } from './metadata'

describe('publication readiness', () => {
  it.each(supportedLocales.map(({ code }) => code))('resolves dynamic copy, metadata and navigation in %s', async locale => {
    const catalog = await loadMessages(locale)
    for (const [page, metadata] of Object.entries(pageMetadata)) {
      const missing = new Set()
      const t = source => {
        if (!Object.hasOwn(catalog, source)) missing.add(source)
        return catalog[source] ?? source
      }
      const html = renderToStaticMarkup(
        <I18nContext.Provider value={{ locale, supportedLocales, t }}>
          <App page={page} />
        </I18nContext.Provider>,
      )
      expect(t(metadata.title)).toBeTruthy()
      expect(t(metadata.description)).toBeTruthy()
      expect([...missing], page).toEqual([])
      expect(html).toContain('site--atlas')
      expect(html).toContain('id="main-content"')
      expect(html.match(/<h1[ >]/g), page).toHaveLength(1)
      expect(html.match(/<option /g)).toHaveLength(supportedLocales.length)
    }
  })
})
