import { TextLink } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { assetPath, links, sitePath } from '../site'
import './showcase.css'
import './workflows.css'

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

function UpdateLedger() {
  const { t, locale } = useI18n()
  const counts = [
    [962, t('Reused')],
    [26, t('Edited')],
    [12, t('New entries')],
  ]
  return (
    <figure className="update-ledger">
      <figcaption>{t('Example update · 1,000 entries')}</figcaption>
      <div className="update-strip" aria-hidden="true">
        {counts.map(([count]) => <i key={count} style={{ flex: count }} />)}
      </div>
      <dl>
        {counts.map(([count, label]) => (
          <div key={count}><dt>{label}</dt><dd>{count.toLocaleString(locale)}</dd></div>
        ))}
      </dl>
    </figure>
  )
}

export function Workflows() {
  const { t, locale } = useI18n()
  const zh = locale === 'zh'
  const extras = [
    ['batch', t('Batch API')],
    ['shell', t('Shell languages')],
    ['archive', t('Project Archive')],
    ['workshop', t('Steam Workshop')],
  ]
  return (
    <section className="workflows" id="workflows" ref={scrollToFragment}>
      <div className="container">
        <div className="workflow-heading">
          <h2>{t('What else can I do with Remis?')}</h2>
          <TextLink href={sitePath('features/')}>Explore all features</TextLink>
        </div>
        <article className="workflow-update">
          <div>
            <h3><span>01</span>{t('Incremental translation')}</h3>
            <p>{t('Compare the new mod with your saved translation. In this example, only 38 entries need attention. Keep the other 962 exactly as you edited them.')}</p>
            <TextLink href={sitePath('features/#incremental')}>Feature details</TextLink>
          </div>
          <UpdateLedger />
        </article>
        <div className="workflow-pair">
          <article>
            <h3><span>02</span>{t('Game glossaries')}</h3>
            <p>{t('For any supported game, ask an Agent to import your English terms and translations. Edit them in Glossary Manager and set project-specific names for your mod.')}</p>
            <p>{t('Victoria 3 and Stellaris come with community glossaries. Probably Stolen includes a reference glossary drawn from official translations. Surviving Mars includes official reference terms for nine target languages.')}</p>
            <footer>
              <TextLink href={zh ? links.glossaryGuide : links.glossaryGuideEn} external>Open the glossary guide</TextLink>
              <TextLink href={sitePath('features/#glossary')}>Feature details</TextLink>
            </footer>
          </article>
          <article>
            <h3><span>03</span>{t('Proofreading')}</h3>
            <p>{t('Compare the source, AI draft and final text side by side. Keep approved translations for the next update.')}</p>
            <p>{t('Filter for warnings, fix a missing variable or a broken tag, then run validation again before export.')}</p>
            <footer>
              <TextLink href={sitePath('features/#review')}>Feature details</TextLink>
              <TextLink href={assetPath(zh ? 'review-zh.png' : 'review-en.png')} external>See the proofreading screen</TextLink>
            </footer>
          </article>
        </div>
        <nav className="workflow-tools" aria-label={t('Features')}>
          {extras.map(([id, label]) => (
            <TextLink key={id} href={sitePath('features/#' + id)}><span>{label}</span></TextLink>
          ))}
        </nav>
      </div>
    </section>
  )
}
