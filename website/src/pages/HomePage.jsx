import { Landing, Workflows } from './WorkflowShowcase'
import { MeasuredText } from '../components/MeasuredText'
import { ButtonLink, SiteShell, TextLink } from '../components/SiteShell'
import { translateDeep, useI18n } from '../i18n/context'
import {
  assetPath,
  pipeline,
  productLayers,
  sitePath,
} from '../site'

function Pipeline() {
  const { t } = useI18n()
  const localizedPipeline = translateDeep(pipeline, t)
  return (
    <div className="pipeline" role="list" aria-label={t('Remis localization pipeline')}>
      {localizedPipeline.map((step) => (
        <article className="pipeline-step" key={step.name} role="listitem">
          <span>{step.index}</span>
          <h3>{step.name}</h3>
          <p>{step.detail}</p>
        </article>
      ))}
    </div>
  )
}

function ProductLayers() {
  const { t } = useI18n()
  const localizedProductLayers = translateDeep(productLayers, t)
  return (
    <div className="product-layer-ledger" role="list" aria-label={t('Remis product layers and delivery status')}>
      {localizedProductLayers.map((layer, index) => (
        <article className="product-layer" key={layer.title} role="listitem">
          <span className="product-layer__index">{layer.index}</span>
          <div className="product-layer__identity">
            <span>{layer.eyebrow}</span>
            <strong className={`delivery-state delivery-state--${productLayers[index].status.toLowerCase().replaceAll(' ', '-')}`}>
              {layer.status}
            </strong>
          </div>
          <div className="product-layer__copy">
            <h3>{layer.title}</h3>
            <p>{layer.body}</p>
          </div>
          <code>{layer.code}</code>
        </article>
      ))}
    </div>
  )
}

export function HomePage() {
  const { t } = useI18n()
  return (
    <SiteShell activePage="home">
      <Landing />
      <Workflows />

      <section className="section section--paper">
        <div className="container">
          <div className="section-heading section-heading--split">
            <div>
              <p className="eyebrow eyebrow--dark">{t('THE WORKFLOW')}</p>
              <MeasuredText as="h2" className="section-title">
                {t('AI where it helps. Deterministic checks where trust matters.')}
              </MeasuredText>
            </div>
            <p>
              {t('Remis does not ask users to trust a chat window with their mod folder. Every model call sits inside a visible product workflow with explicit inputs, validation, recovery, and review.')}
            </p>
          </div>
          <a className="workspace-preview" href={assetPath('screenshot-en-1.webp')} target="_blank" rel="noreferrer">
            <img loading="lazy" src={assetPath('screenshot-en-1.webp')}
              alt={t('Remis desktop application showing the project workspace')} />
          </a>
          <Pipeline />
          <TextLink href={sitePath('engineering/')}>Open the engineering case study</TextLink>
        </div>
      </section>

      <section className="section section--ink">
        <div className="container">
          <div className="section-heading section-heading--split">
            <div>
              <p className="eyebrow">{t('CAPABILITIES · DELIVERY STATUS')}</p>
              <MeasuredText as="h2" className="section-title">
                {t('Built like a product. Explained like a system.')}
              </MeasuredText>
            </div>
            <p>
              {t('The shipped workflow is the product core. RAG and agent layers extend it through explicit boundaries, not by replacing it with a free-roaming bot.')}
            </p>
          </div>
          <ProductLayers />
          <TextLink href={sitePath('roadmap/')}>See what is shipped, in development, and planned</TextLink>
        </div>
      </section>



      <section className="section section--boundary">
        <div className="container inference-boundary">
          <div className="inference-boundary__copy">
            <p className="eyebrow">{t('LOCAL PROJECT CONTROL · PROVIDER-FLEXIBLE INFERENCE')}</p>
            <MeasuredText as="h2" className="section-title section-title--compact">
              {t('Your workspace stays local. Your model choice stays open.')}
            </MeasuredText>
            <p>
              {t('Remis runs as a desktop application and keeps project state in the local workspace. When you choose a cloud provider, the context required for that model request is sent to that provider. A hosted Remis account or cloud project workspace is never required.')}
            </p>
          </div>
          <div className="provider-boundary" aria-label={t('Remis model provider boundary')}>
            <div className="provider-boundary__local">
              <span>{t('ON YOUR MACHINE')}</span>
              <strong>{t('Remis workspace')}</strong>
              <ul>
                <li>{t('Project files and mappings')}</li>
                <li>{t('Glossaries and review history')}</li>
                <li>{t('Validation and deployment state')}</li>
              </ul>
            </div>
            <div className="provider-boundary__bridge" aria-hidden="true">
              <span>{t('required prompt context')}</span>
              <b>→</b>
            </div>
            <div className="provider-boundary__models">
              <span>{t('YOU CHOOSE THE ENDPOINT')}</span>
              <strong>{t('Model inference')}</strong>
              <ul>
                <li>{t('Cloud APIs')}</li>
                <li>Ollama</li>
                <li>{t('OpenAI-compatible services')}</li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      <section className="section section--paper audience-section">
        <div className="container audience-grid">
          <article className="audience-panel audience-panel--player">
            <p className="eyebrow eyebrow--dark">{t('I USE THE PARADOX LAUNCHER')}</p>
            <h2>{t('I just want my mod translated.')}</h2>
            <p>
              {t('Start with the installer, a provider key, and a guided project workflow. No command line. No repository archaeology.')}
            </p>
            <ButtonLink href={sitePath('guide/')} tone="paper">Open the beginner guide</ButtonLink>
          </article>
          <article className="audience-panel audience-panel--engineer">
            <p className="eyebrow">{t('I EVALUATE AI ENGINEERING')}</p>
            <h2>{t('I want the contracts, failure modes, and roadmap.')}</h2>
            <p>
              {t('Inspect the retrieval boundary, schema-bound Copilot design, agent benchmarks, validation loops, and links back to source.')}
            </p>
            <ButtonLink href={sitePath('engineering/')} tone="dark">Open AI Engineering</ButtonLink>
          </article>
        </div>
      </section>

    </SiteShell>
  )
}
