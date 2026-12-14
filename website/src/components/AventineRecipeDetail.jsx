import { AventineBrandMark } from './AventineBenchmarkCharts'
import { formatCost } from './aventineChartData'
import { pilotMeta, pilotRecipes } from '../aventinePilotData'
import { useI18n } from '../i18n/context'

function MetricBar({ label, value, locale }) {
  const percent = new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 1 })
  return (
    <div className="evidence-metric">
      <div><span>{label}</span><strong>{percent.format(value / 100)}</strong></div>
      <span className="evidence-metric__track" aria-hidden="true">
        <span style={{ '--metric': `${value}%` }} />
      </span>
    </div>
  )
}

function DataList({ entries, className = '' }) {
  return (
    <dl className={className}>
      {entries.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
    </dl>
  )
}

export function AventineRecipeDetail({ headingRef, onSelect, selected }) {
  const { locale, t } = useI18n()
  const count = new Intl.NumberFormat(locale)
  const score = new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  const tokens = (value) => value === null ? t('Not recorded') : count.format(value)
  const minutes = new Intl.NumberFormat(locale, { style: 'unit', unit: 'minute' })
  const seconds = new Intl.NumberFormat(locale, { style: 'unit', unit: 'second' })
  const wallTime = Math.round(selected.elapsedSeconds)
  const runtime = minutes.format(Math.floor(wallTime / 60)) + ' ' + seconds.format(wallTime % 60)

  return (
    <section className="aventine-folio__detail" id="explore-results">
      <div className="container">
        <h2 ref={headingRef} tabIndex={-1}>{t('Recipe results')}</h2>
        <div className="aventine-selector" role="group" aria-label={t('Recipe results')}>
          {pilotRecipes.map((recipe) => (
            <button
              aria-controls="recipe-results"
              aria-pressed={recipe.id === selected.id}
              key={recipe.id}
              onClick={() => onSelect(recipe.id)}
              type="button"
            >
              <AventineBrandMark recipe={recipe} />
              {recipe.model}
            </button>
          ))}
        </div>

        <div className="aventine-record" id="recipe-results">
          <div className="aventine-record__summary">
            <div className="aventine-record__model">
              <AventineBrandMark recipe={selected} />
              <div>
                <h3>{selected.model}</h3>
                <p>{selected.provider}</p>
              </div>
            </div>
            <div className="aventine-record__score">
              <strong>{score.format(selected.score)}</strong>
              <span>{t('Pilot Quality Score')} · #{selected.rank}</span>
              <small>{selected.scoreVersion}</small>
              {selected.anchoredPlacement && <span>{t('Provisional placement')}</span>}
            </div>
            <DataList className="aventine-record__counts" entries={[
              [t('Wins'), selected.wins], [t('Losses'), selected.losses],
              [t('Ties'), selected.ties], [t('Unresolved'), selected.unresolved],
            ]} />
          </div>

          <div className="aventine-record__metrics">
            <MetricBar label={t('Soft preference')} value={selected.softPreference} locale={locale} />
            <MetricBar label={t('Hard reliability')} value={selected.hardReliability} locale={locale} />
            <MetricBar label={t('Raw win rate')} value={selected.winRate} locale={locale} />
            <MetricBar label={t('Decision coverage')} value={selected.coverage} locale={locale} />
          </div>

          <div className="aventine-record__telemetry">
            <h3>{t('Run telemetry')}</h3>
            <DataList entries={[
              [t('Wall time for three runs'), runtime],
              [t('Contestant cost'), formatCost(selected, { locale, t })],
              [t('Tasks per hour'), count.format(selected.tasksPerHour)],
              [t('Output tokens'), tokens(selected.outputTokens)],
              [t('Reasoning tokens'), tokens(selected.reasoningTokens)],
              [t('Hard pass'), `${selected.hardPass}/${selected.hardSamples}`],
            ]} />
          </div>

          <div className="aventine-record__parameters">
            <h3>{t('Recipe parameters')}</h3>
            <DataList entries={[
              [t('Model ID'), <code>{selected.modelId}</code>],
              [t('Reasoning level'), <code>{selected.reasoning}</code>],
              [t('Fixture'), t('5 translation tasks + 2 repair tasks × 3 runs')],
              [t('Language direction'), pilotMeta.direction],
              [t('Judge'), 'DeepSeek V4 Flash · low · 8k'],
              [t('Decision contract'), t('hard veto + A/B swap')],
              [t('Aggregate ID'), <code>{selected.aggregateId}</code>],
              [t('Stage policy'), <code>{pilotMeta.stagePolicy}</code>],
            ]} />
          </div>
        </div>
      </div>
    </section>
  )
}
