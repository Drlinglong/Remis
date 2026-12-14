import { ButtonLink, SiteShell, StatusPill, TextLink } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { links, roadmapPhases, sitePath } from '../site'
import './evidence.css'
import './roadmap.css'

export function RoadmapPage() {
  const { t } = useI18n()

  return (
    <SiteShell activePage="roadmap" theme="atlas">
      <div className="evidence-page roadmap-folio">
        <section className="evidence-cover">
          <div className="container evidence-cover__grid">
            <div>
              <h1>{t('Roadmap')}</h1>
              <p>{t('Remis remains a localization product. RAG and agent systems earn their place by reducing setup pain, making quality visible, and removing repetitive work without weakening user control.')}</p>
            </div>
            <ButtonLink href={links.issue132} external>Follow issue #132</ButtonLink>
          </div>
        </section>

        <div className="container roadmap-folio__ledger">
          <ol aria-label={t('Roadmap')}>
            {roadmapPhases.map((phase) => (
              <li className={phase.status === 'Shipped' ? 'is-shipped' : ''} key={phase.title}>
                <div className="roadmap-folio__status">
                  <code>{phase.version}</code>
                  <StatusPill>{phase.status}</StatusPill>
                </div>
                <div>
                  <h2>{t(phase.title)}</h2>
                  <p>{t(phase.summary)}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>

        <section className="roadmap-folio__principles">
          <div className="container">
            <div className="evidence-split">
              <h2>{t('Approval-gated localization workflows')}</h2>
              <p>{t('The model may retrieve, explain, classify, plan, and suggest. Remis owns the action registry, validation, risk level, preview, confirmation, and execution.')}</p>
            </div>
            <ol className="roadmap-folio__sequence">
              <li><strong>{t('READ')}</strong><span>{t('documentation and approved context')}</span></li>
              <li><strong>{t('PROPOSE')}</strong><span>{t('typed answer, intent, or DAG')}</span></li>
              <li><strong>{t('VERIFY')}</strong><span>{t('schema, tools, arguments, and risk')}</span></li>
              <li><strong>{t('CONFIRM')}</strong><span>{t('visible UI gate before writes')}</span></li>
            </ol>
          </div>
        </section>

        <section className="roadmap-folio__closing">
          <div className="container evidence-split">
            <h2>{t('Architecture notes live beside the code.')}</h2>
            <div className="evidence-links">
              <TextLink href={links.issue132} external>Read issue #132</TextLink>
              <TextLink href={links.github} external>View source</TextLink>
              <TextLink href={sitePath('guide/')}>Open beginner guide</TextLink>
            </div>
          </div>
        </section>
      </div>
    </SiteShell>
  )
}
