import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { I18nContext } from '../i18n/context'
import { supportedLocales } from '../i18n/locales'
import { loadMessages } from '../i18n/messages'
import { guideQuestions, guideSteps, links } from '../site'
import { CodexPage } from './CodexPage'
import { GuidePage } from './GuidePage'
import { installPrompt } from './codexPrompt'

describe('public guides', () => {
  it.each(supportedLocales.map(({ code }) => code))('renders complete Agent and desktop guides in %s', async (locale) => {
    const catalog = await loadMessages(locale)
    const t = (source) => catalog[source] ?? source
    const render = (Page) => renderToStaticMarkup(
      <I18nContext.Provider value={{ locale, t, supportedLocales }}>
        <Page />
      </I18nContext.Provider>,
    )

    const escaped = (source) => renderToStaticMarkup(<>{t(source)}</>)
    const agent = render(CodexPage)
    const prompt = catalog[installPrompt]
    expect(prompt).toContain('https://github.com/Drlinglong/Remis')
    expect(prompt).toContain('Agent Skill')
    if (locale !== 'en') expect(prompt).not.toBe(installPrompt)
    expect(agent).toContain(prompt.split('\n\n')[0])
    const tools = agent.split('class="guide-tool-strip"')[1].split('</section>')[0]
    expect(tools).toContain('DeepSeek Harness')
    expect(tools).toContain('/vendors/deepseek.png')
    expect(tools).toContain('/vendors/cursor.svg')
    expect(agent).toContain('id="batch"')
    expect(agent).toContain('id="developers"')
    expect(agent).toContain('role="status"')
    expect(agent).toContain(links.agentSkill)
    expect(agent).toContain(links.agentQuickstart)
    expect(agent).toContain(links.agentApi)

    const beginner = render(GuidePage)
    const workflow = beginner.split('class="guide-itinerary"')[1].split('</ol>')[0]
    let stepEnd = 0
    for (const step of guideSteps) {
      const stepStart = workflow.indexOf('>' + escaped(step.title) + '</h3>')
      expect(stepStart).toBeGreaterThan(stepEnd)
      stepEnd = stepStart
    }
    expect(beginner).toContain(locale === 'zh' ? 'project-zh.png' : 'project-en.png')
    expect(beginner.match(/<details>/g)).toHaveLength(guideQuestions.length)
    expect(beginner.indexOf('<strong>' + escaped('Original mod'))).toBeLessThan(beginner.indexOf('<strong>' + escaped('Remis localization')))
    expect(beginner).toContain('aria-label="' + escaped('Correct launcher load order') + '"')
  })
})
