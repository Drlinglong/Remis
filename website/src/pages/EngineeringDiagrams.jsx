import { useI18n } from '../i18n/context'

const glyphs = {
  files: 'M5 3h9l5 5v13H5zm9 0v5h5M8 12h8m-8 4h8',
  context: 'M3 5h7a3 3 0 0 1 2 2 3 3 0 0 1 2-2h7v14h-7a3 3 0 0 0-2 2 3 3 0 0 0-2-2H3zm9 2v14M6 9h3m-3 4h3m6-4h3m-3 4h3',
  model: 'M12 3v18m-9-9h18M6 6l12 12M6 18 18 6M12 8l4 4-4 4-4-4z',
  control: 'M12 2 21 7v10l-9 5-9-5V7zm-4 10 3 3 5-6',
  review: 'M5 21v-5l11-11 4 4L9 20zm9-14 4 4M3 21h18',
  compare: 'M4 8h15m-4-4 4 4-4 4m5 4H5m4-4-4 4 4 4',
  reuse: 'M20 8H8a4 4 0 0 0 0 8h12m-4-4 4 4-4 4M8 4 4 8l4 4',
  scan: 'M4 8V4h4m8 0h4v4m0 8v4h-4m-8 0H4v-4m0-4h16',
}

// Start each diagram's single pass when its readers can see it.
function runDiagramMotion(figure) {
  if (!figure || typeof IntersectionObserver === 'undefined') return
  const observer = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return
    figure.dataset.visible = 'true'
    observer.disconnect()
  }, { threshold: 0.25 })
  observer.observe(figure)
  return () => observer.disconnect()
}

function Node({ icon, title, children, emphasis }) {
  return (
    <div className={'eng-node' + (emphasis ? ' eng-node--' + emphasis : '')}>
      <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
        <path d={glyphs[icon]} />
      </svg>
      <strong>{title}</strong>
      {children && <small>{children}</small>}
    </div>
  )
}

const arrowPaths = {
  one: ['M50 0V100', 'M48.7 76L50 98L51.3 76'],
  split: ['M50 0V48H25V100M50 48H75V100', 'M23.7 76L25 98L26.3 76M73.7 76L75 98L76.3 76'],
  join: ['M25 0V48H75V0M50 48V100', 'M48.7 76L50 98L51.3 76'],
  triple: ['M16.667 0V48H83.333V0M50 0V100', 'M48.7 76L50 98L51.3 76'],
}

function Arrow({ type = 'one', step = 0 }) {
  const [path, head] = arrowPaths[type]
  return (
    <svg className={'eng-arrow eng-arrow--' + type} viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"
      style={{ '--eng-step': step }}>
      <path d={path} />
      <path className="eng-arrow__trace" d={path} pathLength="1" />
      <path d={head} className="eng-arrow__head" />
    </svg>
  )
}

function Diagram({ children, label, caption, className = '' }) {
  return (
    <figure className={'eng-diagram ' + className} ref={runDiagramMotion} aria-label={label}>
      {children}
      {caption && <figcaption>{caption}</figcaption>}
    </figure>
  )
}

export function SystemMap() {
  const { t } = useI18n()
  return (
    <Diagram className="eng-system" label={t('Remis localization intelligence system map')}
      caption={t('Model output crosses a validation boundary before it can become product state.')}>
      <div className="eng-fan eng-fan--three">
        <Node icon="files" title={t('GAME FILES')}>{t('keys · structure · source text')}</Node>
        <Node icon="context" title={t('PROJECT CONTEXT')}>{t('glossary · history · parent entries')}</Node>
        <Node icon="model" title={t('MODEL PROVIDER')}>{t('cloud API · Ollama · compatible endpoint')}</Node>
      </div>
      <Arrow type="triple" />
      <Node icon="control" title={t('REMIS CONTROL PLANE')} emphasis="gate">
        {t('schemas · validators · native handlers')}
      </Node>
      <Arrow step={1} />
      <Node icon="review" title={t('HUMAN REVIEW')}>{t('compare · approve · deploy')}</Node>
    </Diagram>
  )
}

function ProjectFlow() {
  const { t } = useI18n()
  return (
    <>
      <div className="eng-fan eng-fan--three">
        <Node icon="files" title={t('Original mod')}>{t('keys · structure · source text')}</Node>
        <Node icon="context" title={t('Glossaries and review history')} />
        <Node icon="model" title={t('Model inference')} />
      </div>
      <Arrow type="triple" />
      <Node icon="control" title={t('Remis workspace')} emphasis="gate">
        <code>.remis_project.json</code>
      </Node>
      <Arrow step={1} />
      <Node icon="review" title={t('Proofread and deploy')}>{t('Export and deployment')}</Node>
    </>
  )
}

function IncrementalFlow() {
  const { t } = useI18n()
  return (
    <>
      <Node icon="compare" title={t('Compare with the previous version')}>{t('Original mod')}</Node>
      <Arrow type="split" />
      <div className="eng-fan">
        <Node icon="reuse" title={t('Reuse saved translations')} emphasis="gate"><code>mods_cache.sqlite</code></Node>
        <Node icon="model" title={t('Translate changed and new entries')}>{t('Model inference')}</Node>
      </div>
      <Arrow type="join" step={1} />
      <Node icon="control" title={t('Merge and validate')}>{t('Review and reuse')}</Node>
    </>
  )
}

function RepairFlow() {
  const { t } = useI18n()
  return (
    <>
      <div className="eng-fan">
        <Node icon="scan" title={t('Scan for errors')}>{t('Syntax, variables and damaged entries')}</Node>
        <Node icon="context" title={t('Collect repair context')}>{t('glossary · history · parent entries')}</Node>
      </div>
      <Arrow type="join" />
      <div className="eng-retry">
        <Node icon="model" title={t('Propose a patch')} />
        <Arrow step={1} />
        <Node icon="control" title={t('Validate')} emphasis="gate">{t('Preserve Paradox keys, variables, tags, and encoding.')}</Node>
        <svg className="eng-retry__path" viewBox="0 0 24 100" preserveAspectRatio="none" aria-hidden="true">
          <path d="M0 82H12q7 0 7-6V24q0-6-7-6H0" />
          <path className="eng-arrow__trace" pathLength="1" d="M0 82H12q7 0 7-6V24q0-6-7-6H0" />
          <path d="m6 15-5 3 5 3" />
        </svg>
      </div>
      <Arrow step={3} />
      <Node icon="review" title={t('Review verified repairs and unresolved cases')} />
      <span className="eng-retry__caption"><span aria-hidden="true">↶</span> {t('Retry with diagnostics')}</span>
    </>
  )
}

export function WorkflowDiagram({ index, title }) {
  const Flow = { '01': ProjectFlow, '02': IncrementalFlow, '03': RepairFlow }[index]
  return (
    <Diagram label={title}>
      <Flow />
    </Diagram>
  )
}