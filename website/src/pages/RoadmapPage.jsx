import { ButtonLink, SiteShell, StatusPill } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { links, roadmapPhases } from '../site'
import './evidence.css'
import './roadmap.css'

export function RoadmapPage() {
  const { t, locale } = useI18n()
  const month = new Intl.DateTimeFormat(locale, { year: 'numeric', month: 'long', timeZone: 'UTC' })

  return (
    <SiteShell activePage="roadmap" theme="atlas">
      <div className="evidence-page roadmap-folio">
        <section className="evidence-cover">
          <div className="container evidence-cover__grid">
            <div>
              <h1>{t('Roadmap')}</h1>
              <p>{t('From the first translation to maintaining a mod across updates, here are the milestones that changed how you use Remis.')}</p>
            </div>
            <ButtonLink href="#next" tone="agent">What would you like Remis to do next?</ButtonLink>
          </div>
        </section>

        <div className="container roadmap-folio__ledger">
          <ol aria-label={t('Roadmap')}>
            {roadmapPhases.map((phase) => (
              <li className={phase.status === 'Shipped' ? 'is-shipped' : ''} key={phase.version}>
                <div className="roadmap-folio__status">
                  <time dateTime={phase.date}>{month.format(new Date(phase.date))}</time>
                  <a href={`${links.github}/releases/tag/${phase.version}`}>
                    <code>{phase.version.split('-')[0]}{phase.version.includes('-agent') && ' · Agent'}</code> ↗
                  </a>
                  {phase.status !== 'Shipped' && <StatusPill>{phase.status}</StatusPill>}
                </div>
                <div>
                  <h2>{t(phase.title)}</h2>
                  <p>{t(phase.summary)}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>

        <section className="roadmap-invitation" id="next">
          <div className="container">
            <div className="roadmap-future" aria-hidden="true">
              <svg viewBox="0 0 145 44" fill="none">
                <circle cx="6" cy="22" r="4" />
                <path d="M11 22H140M122 5L140 22L122 39" />
              </svg>
              ???
            </div>
            <div>
              <h2>{t('What would you like Remis to do next?')}</h2>
              <p>{t('Which game should we support? What feature would make translating your mods easier? Tell us in a GitHub issue.')}</p>
              <ButtonLink href={links.newIssue} tone="agent" external>Suggest an idea on GitHub</ButtonLink>
            </div>
          </div>
        </section>
      </div>
    </SiteShell>
  )
}
