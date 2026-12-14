import { getVendorLogo } from '../vendorLogos'
import { pilotRecipes } from '../aventinePilotData'
import { costRanking, costTicks, formatCost, getParetoFrontier, plottedRecipes, scatterPosition, scoreTicks, speedRanking } from './aventineChartData'

export function AventineBrandMark({ recipe }) {
  const logo = getVendorLogo(recipe.vendorId)
  return (
    <span className={`aventine-brand aventine-brand--${recipe.id}`} aria-hidden="true">
      {logo ? <img alt="" src={logo.src} /> : recipe.vendorMark}
    </span>
  )
}

function ChartCard({ id, title, children, note }) {
  return (
    <article className="aa-chart-card" id={id}>
      <header className="aa-chart-card__header"><h2>{title}</h2></header>
      {children}
      {note && <footer className="aa-chart-card__footer">{note}</footer>}
    </article>
  )
}

function RankingBars({ recipes, getValue, formatValue, label, max, onSelect, selectedId }) {
  return (
    <ol className="aventine-ranking" aria-label={label}>
      {recipes.map((recipe) => {
        const value = getValue(recipe)
        return (
          <li key={recipe.id}>
            <button
              aria-controls="recipe-results"
              aria-pressed={recipe.id === selectedId}
              className="aventine-ranking__row"
              onClick={() => onSelect(recipe.id)}
              type="button"
            >
              <AventineBrandMark recipe={recipe} />
              <span>{recipe.model}</span>
              <span className="aventine-ranking__track" aria-hidden="true">
                {value !== null && <span style={{ '--share': `${100 * value / max}%`, '--recipe-color': recipe.color }} />}
              </span>
              <strong>{formatValue(recipe)}</strong>
            </button>
          </li>
        )
      })}
    </ol>
  )
}

function ParetoFrontier() {
  const points = getParetoFrontier(plottedRecipes).map((recipe) => {
    const { x, y } = scatterPosition(recipe)
    return `${x},${100 - y}`
  }).join(' ')
  return (
    <svg aria-hidden="true" className="aa-scatter__pareto" preserveAspectRatio="none" viewBox="0 0 100 100">
      <polyline points={points} />
    </svg>
  )
}

function IntelligenceCostScatter({ locale, onSelect, selectedId, t }) {
  const decimal = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 })
  const axisCost = new Intl.NumberFormat(locale, { style: 'decimal', minimumFractionDigits: 0, maximumFractionDigits: 1 })
  return (
    <div className="aventine-scatter">
      <div className="aventine-scatter__legend">
        <span>{t('Pilot Quality Score')}</span>
        <span><i aria-hidden="true" />{t('Pareto frontier')}</span>
      </div>
      <div className="aventine-scatter__plot" role="group" aria-label={t('Quality versus cost')}>
        <ParetoFrontier />
        <div className="aventine-scatter__y" aria-hidden="true">
          {scoreTicks.map((value, index) => (
            <span key={value} style={{ '--tick': `${index * 25}%` }}>{decimal.format(value)}</span>
          ))}
        </div>
        {plottedRecipes.map((recipe) => {
          const { x, y } = scatterPosition(recipe)
          const reading = `${decimal.format(recipe.score)} / ${formatCost(recipe, { locale, per100: true, t })}`
          return (
            <button
              aria-controls="recipe-results"
              aria-label={`${recipe.model} · ${reading}`}
              aria-pressed={recipe.id === selectedId}
              className="aa-scatter__point"
              key={recipe.id}
              onClick={() => onSelect(recipe.id)}
              style={{ '--point-color': recipe.color, '--x': `${x}%`, '--y': `${y}%` }}
              type="button"
            >
              <span className={x >= 60 ? 'at-right' : ''} aria-hidden="true">{recipe.model}<small>{reading}</small></span>
              <i />
            </button>
          )
        })}
        <div className="aventine-scatter__x" aria-hidden="true">
          {costTicks.map((value, index) => (
            <span key={value} style={{ '--tick': `${index * 25}%` }}>{axisCost.format(value)}</span>
          ))}
        </div>
      </div>
      <p className="aventine-scatter__axis">{t('Cost per 100 tasks')} · USD</p>
      <ul className="aventine-scatter__key" aria-label={t('Model key')}>
        {pilotRecipes.map((recipe) => (
          <li key={recipe.id}>
            <button
              aria-controls="recipe-results"
              aria-pressed={recipe.id === selectedId}
              onClick={() => onSelect(recipe.id)}
              type="button"
            >
              <span style={{ '--point-color': recipe.color }} aria-hidden="true" />
              {recipe.model}{recipe.costKind === 'local-hardware' ? ` · ${t('Local GPU')}` : ''}
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function AventineBenchmarkCharts({ locale, onSelect, selectedId, t }) {
  const decimal = new Intl.NumberFormat(locale, { maximumFractionDigits: 1 })
  const score = new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  return (
    <div className="aventine-charts">
      <nav className="aventine-chart-nav" aria-label={t('Aventine project evidence')}>
        <a href="#intelligence">{t('Pilot Quality Score')}</a>
        <a href="#speed">{t('Tasks per hour')}</a>
        <a href="#cost-per-100">{t('Cost per 100 tasks')}</a>
        <a href="#intelligence-vs-cost">{t('Quality versus cost')}</a>
        <a href="#explore-results">{t('Recipe results')}</a>
      </nav>

      <ChartCard
        id="intelligence"
        title={t('Pilot Quality Score')}
        note={t('60% soft preference and 40% hard reliability. Provisional placements use fixed anchors.')}
      >
        <RankingBars
          formatValue={(recipe) => score.format(recipe.score)}
          getValue={(recipe) => recipe.score}
          label={t('Pilot Quality Score')}
          max={100}
          onSelect={onSelect}
          recipes={pilotRecipes}
          selectedId={selectedId}
        />
      </ChartCard>

      <ChartCard id="speed" title={t('Tasks per hour')} note={t('Wall time includes provider queueing and network transport.')}>
        <RankingBars
          formatValue={(recipe) => decimal.format(recipe.tasksPerHour)}
          getValue={(recipe) => recipe.tasksPerHour}
          label={t('Tasks per hour')}
          max={speedRanking[0].tasksPerHour}
          onSelect={onSelect}
          recipes={speedRanking}
          selectedId={selectedId}
        />
      </ChartCard>

      <ChartCard id="cost-per-100" title={t('Cost per 100 tasks')} note={t('Google Standard and run-date OpenRouter pricing in USD. Judge cost excluded.')}>
        <RankingBars
          formatValue={(recipe) => formatCost(recipe, { locale, per100: true, t })}
          getValue={(recipe) => recipe.costPer100}
          label={t('Cost per 100 tasks')}
          max={costTicks.at(-1)}
          onSelect={onSelect}
          recipes={costRanking}
          selectedId={selectedId}
        />
      </ChartCard>

      <ChartCard id="intelligence-vs-cost" title={t('Quality versus cost')} note={t('Free tier reflects the provider benefit used for this run. Local GPU cost excludes electricity and hardware and is unranked.')}>
        <IntelligenceCostScatter locale={locale} onSelect={onSelect} selectedId={selectedId} t={t} />
      </ChartCard>
    </div>
  )
}
