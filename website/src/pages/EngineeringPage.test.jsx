import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { I18nContext } from '../i18n/context'
import { supportedLocales } from '../i18n/locales'
import { loadMessages } from '../i18n/messages'
import { links, sitePath } from '../site'
import { EngineeringPage } from './EngineeringPage'

const diagramLabels = [
  'GAME FILES',
  'REMIS CONTROL PLANE',
  'Original mod',
  'Proofread and deploy',
  'Compare with the previous version',
  'Reuse saved translations',
  'Translate changed and new entries',
  'Merge and validate',
  'Scan for errors',
  'Collect repair context',
  'Propose a patch',
  'Retry with diagnostics',
  'Review verified repairs and unresolved cases',
]

describe('engineering workflows', () => {
  it.each(supportedLocales.map(({ code }) => [code]))('renders all four diagrams in %s', async locale => {
    const catalog = await loadMessages(locale)
    const html = renderToStaticMarkup(
      <I18nContext.Provider value={{ locale, t: source => catalog[source] ?? source, supportedLocales }}>
        <EngineeringPage />
      </I18nContext.Provider>,
    )
    expect(html).toContain('site--atlas')
    expect(html).toContain(links.issue132)
    expect(html).toContain(sitePath('engineering/aventine/'))
    expect(html.match(/<figure class="eng-diagram /g)).toHaveLength(4)
    expect(html).not.toContain('workflow.svg')
    expect(html).toContain('.remis_project.json')
    expect(html).toContain('mods_cache.sqlite')
    for (const label of diagramLabels) {
      expect(catalog[label], label).toBeTruthy()
      expect(html).toContain(renderToStaticMarkup(<>{catalog[label]}</>))
    }
  })
})