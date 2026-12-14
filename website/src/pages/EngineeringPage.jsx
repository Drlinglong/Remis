import { ButtonLink, SiteShell, StatusPill, TextLink } from '../components/SiteShell'
import { translateDeep, useI18n } from '../i18n/context'
import { benchmarkMetrics, copilotLayers, links, sitePath, workflowDiagrams } from '../site'
import { SystemMap, WorkflowDiagram } from './EngineeringDiagrams'
import './engineering.css'

function EngineeringHero() {
  const { t } = useI18n()
  return (
    <section className="eng-hero eng-dark">
      <div className="container eng-hero__layout">
        <div>
          <p className="eng-kicker">{t('AI Engineering')}</p>
          <h1>{t('How Remis validates AI localization')}</h1>
          <p className="eng-lead">
            {t('Remis coordinates game structure, project memory, provider-flexible inference, deterministic validation, and human review. The model proposes. The product decides what is safe to accept.')}
          </p>
          <div className="eng-actions">
            <ButtonLink href={links.issue132} external>Read architecture issue #132</ButtonLink>
            <TextLink href="#workflows">Trace the shipped workflows</TextLink>
          </div>
        </div>
        <SystemMap />
      </div>
    </section>
  )
}

function WorkflowChapter({ workflow }) {
  const { t } = useI18n()
  return (
    <article className="eng-chapter">
      <div className="eng-chapter__heading">
        <span aria-hidden="true">{workflow.index}</span>
        <h3>{workflow.title}</h3>
      </div>
      <div className="eng-chapter__layout">
        <WorkflowDiagram index={workflow.index} title={workflow.title} />
        <dl className="eng-workflow-notes">
          <div><dt>{t('Inputs')}</dt><dd>{workflow.input}</dd></div>
          <div><dt>{t('Saved state')}</dt><dd>{workflow.state}</dd></div>
          <div><dt>{t('Model role')}</dt><dd>{workflow.model}</dd></div>
          <div><dt>{t('Recovery')}</dt><dd>{workflow.recovery}</dd></div>
        </dl>
      </div>
    </article>
  )
}

function scrollToWorkflows(node) {
  if (node && window.location.hash === '#workflows') node.scrollIntoView({ behavior: 'instant' })
}

function Workflows() {
  const { t } = useI18n()
  return (
    <section className="eng-section" id="workflows" ref={scrollToWorkflows}>
      <div className="container">
        <h2>{t('Three workflows that make the architecture real.')}</h2>
        {translateDeep(workflowDiagrams, t).map(workflow => (
          <WorkflowChapter key={workflow.index} workflow={workflow} />
        ))}
      </div>
    </section>
  )
}

function ControlBoundary() {
  const { t } = useI18n()
  return (
    <section className="eng-section eng-section--vellum">
      <div className="container">
        <div className="eng-heading">
          <div>
            <p className="eng-kicker">{t('THE CONTROL BOUNDARY')}</p>
            <h2>{t('Retrieve. Structure. Validate. Confirm. Execute.')}</h2>
          </div>
          <p>{t('The model may retrieve, explain, classify, plan, and suggest. Remis owns the action registry, validation, risk level, preview, confirmation, and execution.')}</p>
        </div>
        <div className="eng-control">
          {copilotLayers.map(({ eyebrow, name, description, status }) => (
            <article key={name}>
              <p className="eng-kicker">{t(eyebrow)}</p>
              <h3>{t(name)}</h3>
              <p>{t(description)}</p>
              <StatusPill>{status}</StatusPill>
            </article>
          ))}
        </div>
        <ol className="eng-rule">
          <li>{t('MODEL PROPOSES')}</li>
          <li>{t('REMIS VALIDATES')}</li>
          <li>{t('UI EXPLAINS')}</li>
          <li>{t('HUMAN CONFIRMS')}</li>
        </ol>
      </div>
    </section>
  )
}

function TranslationQA() {
  const { t } = useI18n()
  return (
    <section className="eng-section">
      <div className="container eng-heading">
        <div>
          <p className="eng-kicker">{t('READ-ONLY TRANSLATION QA COPILOT')}</p>
          <h2>{t('Quality judgement with context, evidence, and no silent mutation.')}</h2>
          <p>{t('A child localization key can retrieve its parent event, decision, or journal entry before the system evaluates tone. The result is a report, not an automatic overwrite.')}</p>
        </div>
        <article className="eng-report" aria-label={t('Example translation quality report')}>
          <header>
            <h3>{t('TRANSLATION QUALITY REPORT')}</h3>
            <StatusPill>Research track</StatusPill>
          </header>
          <dl>
            <div><dt>{t('Overall')}</dt><dd>{t('Usable, proofreading recommended')}</dd></div>
            <div><dt>{t('Format risk')}</dt><dd>{t('Low')}</dd></div>
            <div><dt>{t('Terminology')}</dt><dd>{t('Medium consistency')}</dd></div>
            <div><dt>{t('Context naturalness')}</dt><dd>{t('Good')}</dd></div>
            <div><dt>{t('Write access')}</dt><dd>{t('Disabled')}</dd></div>
          </dl>
          <div className="eng-report__finding">
            <span className="eng-kicker">{t('STYLE SUGGESTION')}</span>
            <p><span lang="en">“The Senate shall endure”</span> → <span lang="zh">“元老院必将长存”</span></p>
            <small>{t('Reason: ceremonial political register · Confidence: medium')}</small>
          </div>
        </article>
      </div>
    </section>
  )
}

function Benchmarks() {
  const { t } = useI18n()
  return (
    <section className="eng-section eng-dark">
      <div className="container eng-heading">
        <div>
          <p className="eng-kicker">{t('AGENT EVALUATION')}</p>
          <h2>{t('Benchmark the work removed, not how intelligent the model sounds.')}</h2>
          <p>{t('A Remis agent succeeds when it closes the scan–repair–rescan loop at an acceptable cost and leaves fewer repetitive steps for the user.')}</p>
          <TextLink href={sitePath('engineering/aventine/')}>See Aventine results</TextLink>
        </div>
        <dl className="eng-metrics">
          {benchmarkMetrics.map(([metric, question]) => (
            <div key={metric}><dt><code>{metric}</code></dt><dd>{t(question)}</dd></div>
          ))}
        </dl>
      </div>
    </section>
  )
}

function SafetyRules() {
  const { t } = useI18n()
  return (
    <section className="eng-section eng-section--vellum">
      <div className="container eng-heading">
        <div>
          <p className="eng-kicker">{t('NON-NEGOTIABLE SAFETY RULES')}</p>
          <h2>{t('The model never gets a blank cheque.')}</h2>
          <div className="eng-actions">
            <TextLink href={sitePath('roadmap/')}>See delivery status</TextLink>
            <TextLink href={links.github} external>Inspect the repository</TextLink>
          </div>
        </div>
        <ul className="eng-safety">
          <li>{t('Do not index API keys or secrets.')}</li>
          <li>{t('Do not index arbitrary user mod content by default.')}</li>
          <li>{t('Reject actions outside the Remis-owned registry.')}</li>
          <li>{t('Require explicit confirmation before every write.')}</li>
          <li>{t('Log action results for inspection and debugging.')}</li>
        </ul>
      </div>
    </section>
  )
}

export function EngineeringPage() {
  return (
    <SiteShell activePage="engineering" theme="atlas">
      <div className="engineering">
        <EngineeringHero />
        <Workflows />
        <ControlBoundary />
        <TranslationQA />
        <Benchmarks />
        <SafetyRules />
      </div>
    </SiteShell>
  )
}