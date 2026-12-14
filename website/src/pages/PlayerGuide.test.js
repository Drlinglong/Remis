import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { I18nContext } from '../i18n/context'
import { sitePath } from '../site'
import { AgentIntroduction, Comparison } from './PlayerGuide'

function render(component) {
  return renderToStaticMarkup(createElement(
    I18nContext.Provider,
    { value: { t: (source) => source } },
    createElement(component),
  ))
}

describe('home player guide', () => {
  it('opens on the update request and offers two other tasks', () => {
    const html = render(AgentIntroduction)

    expect(html).toContain('id="agent"')
    expect(html).toContain('aria-pressed="true">Check an update')
    expect(html).toContain('aria-pressed="false">Prepare a translation')
    expect(html).toContain('aria-pressed="false">Review a draft')
    expect(html).toContain('before making any paid calls.</blockquote>')
    expect(html).toContain('>Copy request</button>')
    expect(html).toContain(`href="${sitePath('codex/')}"`)
  })

  it('relates the paste and project examples to the same three tasks', () => {
    const html = render(Comparison)

    expect(html).toContain('<th scope="col">Pasting text</th><th scope="col">Remis</th>')
    expect(html.match(/scope="row"/g)).toHaveLength(3)
    expect(html).toContain('a missing $COUNTRY$ variable')
    expect(html).toContain(`href="${sitePath('guide/')}"`)
  })
})
