import { TextLink } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { links, sitePath } from '../site'
import './showcase.css'

// The locale catalog loads after navigation, when the browser has already sought the fragment.
function scrollToFragment(node) {
  if (node && window.location.hash === '#' + node.id) node.scrollIntoView({ behavior: 'instant' })
}

export function BatchExample() {
  const { t } = useI18n()
  return (
    <section id="batch" ref={scrollToFragment} className="batch-example">
      <div className="container">
        <div>
          <span className="edition">{t('External agent · API only')}</span>
          <h2>OpenAI Batch</h2>
          <p>{t('After the provider accepts your job, you can turn off your PC. Retrieve and validate the results later through Remis.')}</p>
          <TextLink href={links.batchGuide} external>Read the Batch guide</TextLink>
        </div>
        <blockquote>
          <strong>{t('Ask Codex or Claude Code')}</strong>
          <p>{t('Check which Batch providers this Remis project supports. Show the files and terminology version you would use. Do not submit a paid job.')}</p>
        </blockquote>
      </div>
    </section>
  )
}

export function Workflows() {
  const { t, locale } = useI18n()
  return (
    <section className="workflows" id="workflows" ref={scrollToFragment}>
      <div className="container">
        <div className="workflow-heading">
          <h2>{t('What else can I do with Remis?')}</h2>
        </div>
        <div className="workflow-list">
          <article>
            <span>01 / {t('Desktop app')}</span>
            <h3>{t('Game glossaries')}</h3>
            <p>{t('Browse and edit 851 Probably Stolen terms in eight languages in Glossary Manager. Mod import requires the development build and an external agent.')}</p>
            <footer>
              <TextLink href={locale === 'zh' ? links.glossaryGuide : links.glossaryGuideEn} external>Open the glossary guide</TextLink>
              <TextLink href={locale === 'zh' ? links.stolenGuide : links.stolenGuideEn} external>Mod import guide</TextLink>
            </footer>
          </article>
          <article>
            <span>02 / {t('External agent · API only')}</span>
            <h3>OpenAI Batch</h3>
            <p>{t('After the provider accepts your job, you can turn off your PC. Retrieve and validate the results later through Remis.')}</p>
            <footer><TextLink href={sitePath('codex/#batch')}>Ask Codex or Claude Code</TextLink></footer>
          </article>
          <article>
            <span>03 / {t('Desktop app')}</span>
            <h3>{t('Project Archive')}</h3>
            <p>{t('Reuse names, places and story events across updates with a versioned record of your sources.')}</p>
            <footer><TextLink href={locale === 'zh' ? links.archiveGuideZh : links.archiveGuideEn} external>Project Archive</TextLink></footer>
          </article>
        </div>
      </div>
    </section>
  )
}
