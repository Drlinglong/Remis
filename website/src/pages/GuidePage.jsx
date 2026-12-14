import { ButtonLink, SiteShell, TextLink } from '../components/SiteShell'
import { translateDeep, useI18n } from '../i18n/context'
import { assetPath, guideQuestions, guideSteps, links, sitePath } from '../site'
import { Atlas } from './Atlas'
import './guides.css'

function GuideIntroduction() {
  const { t, locale } = useI18n()
  return (
    <section className="guide-cover guide-ink">
      <Atlas />
      <div className="container guide-cover__grid">
        <header>
          <p className="guide-kicker">{t('Beginner Guide')}</p>
          <h1>{t('From installer to a working localization mod.')}</h1>
          <p>{t('If you can install a Paradox mod and use the launcher, you can use Remis. The AI system stays behind a project workflow with visible progress and proofreading before deployment.')}</p>
          <div className="guide-actions">
            <ButtonLink href={links.releases} tone="agent" external>Download the latest installer</ButtonLink>
            <TextLink href={links.documentation} external>Open full documentation</TextLink>
          </div>
        </header>
        <figure className="guide-screen">
          <img src={assetPath(locale === 'zh' ? 'project-zh.png' : 'project-en.png')} alt={t('Remis project status screen')} />
          <figcaption>{t('Remis project workspace')}</figcaption>
        </figure>
      </div>
    </section>
  )
}

function LauncherOrder() {
  const { t } = useI18n()
  return (
    <section className="guide-launcher guide-ink">
      <h2>{t('Load the localization mod after the original mod.')}</h2>
      <ol aria-label={t('Correct launcher load order')}>
        <li><strong>{t('Original mod')}</strong><small>{t('gameplay and source localization')}</small></li>
        <li><strong>{t('Remis localization')}</strong><small>{t('translated files override the originals')}</small></li>
      </ol>
    </section>
  )
}

function GuideWorkflow() {
  const { t } = useI18n()
  const steps = translateDeep(guideSteps, t)
  return (
    <section className="guide-chapter">
      <div className="container guide-workflow">
        <div>
          <h2>{t('FIVE STEPS')}</h2>
          <p className="guide-intro">{t('Remis includes demo mods for supported Paradox games, so you can learn the workflow before pointing it at a real project.')}</p>
          <ol className="guide-itinerary">
            {steps.map((step) => (
              <li key={step.number}>
                <span aria-hidden="true">{step.number}</span>
                <div>
                  <h3>{step.title}</h3>
                  <p>{step.summary}</p>
                  <TextLink href={step.href} external={step.href.startsWith('http')}>{step.action}</TextLink>
                </div>
              </li>
            ))}
          </ol>
        </div>
        <LauncherOrder />
      </div>
    </section>
  )
}

function GuideQuestions() {
  const { t } = useI18n()
  return (
    <section className="guide-chapter guide-chapter--tinted">
      <div className="container guide-split">
        <h2>{t('COMMON QUESTIONS')}</h2>
        <div className="guide-questions">
          {translateDeep(guideQuestions, t).map(({ question, answer }) => (
            <details key={question}>
              <summary>{question}</summary>
              <p>{answer}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  )
}

function GuideResources() {
  const { t } = useI18n()
  return (
    <section className="guide-chapter guide-ink">
      <div className="container guide-split">
        <div>
          <p className="guide-kicker">{t('NEED MORE HELP?')}</p>
          <h2>{t('Use with an AI Agent')}</h2>
          <p className="guide-intro">{t('Ask an agent to inspect your mod and show you a plan before starting the translation.')}</p>
        </div>
        <div className="guide-resources">
          <TextLink href={sitePath('codex/')}>Use with an AI Agent</TextLink>
          <TextLink href={links.documentation} external>Browse documentation</TextLink>
          <TextLink href={links.discussions} external>Ask the community</TextLink>
        </div>
      </div>
    </section>
  )
}

export function GuidePage() {
  return (
    <SiteShell activePage="guide" theme="atlas">
      <div className="guide-edition">
        <GuideIntroduction />
        <GuideWorkflow />
        <GuideQuestions />
        <GuideResources />
      </div>
    </SiteShell>
  )
}
