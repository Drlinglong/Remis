import { useRef, useState } from 'react'
import { AventineBenchmarkCharts } from '../components/AventineBenchmarkCharts'
import { AventineRecipeDetail } from '../components/AventineRecipeDetail'
import { ButtonLink, SiteShell, TextLink } from '../components/SiteShell'
import { formatPilotDate, pilotMeta, pilotRecipes } from '../aventinePilotData'
import { useI18n } from '../i18n/context'
import { links, sitePath } from '../site'
import './evidence.css'
import './aventine.css'

export function AventinePage() {
  const { locale, t } = useI18n()
  const [selectedId, setSelectedId] = useState(pilotRecipes[0].id)
  const selected = pilotRecipes.find((recipe) => recipe.id === selectedId)
  const detailHeading = useRef(null)
  const recordedDate = formatPilotDate(locale)

  function inspectFromChart(id) {
    setSelectedId(id)
    detailHeading.current?.focus({ preventScroll: true })
    detailHeading.current?.scrollIntoView({ block: 'start' })
  }

  return (
    <SiteShell activePage="engineering" theme="atlas">
      <div className="evidence-page aventine-folio">
        <section className="evidence-cover">
          <div className="container evidence-cover__grid">
            <div>
              <p className="evidence-cover__label">Aventine</p>
              <h1>{t('Translation recipe pilot')}</h1>
              <p>{t('A model name cannot explain why a translation succeeded. Aventine evaluates the complete recipe and preserves the exact inputs, policies, and evidence behind every result.')}</p>
              <p className="aventine-folio__edition"><time dateTime={pilotMeta.updated}>{recordedDate}</time> · {pilotMeta.scoreVersion}</p>
            </div>
            <dl className="aventine-folio__facts">
              <div><dt>{t('Recipes')}</dt><dd>{pilotMeta.recipes}</dd></div>
              <div><dt>{t('Hard tasks per recipe')}</dt><dd>{pilotMeta.hardTasksPerRecipe}</dd></div>
              <div><dt>{t('Pairwise reports')}</dt><dd>{pilotMeta.pairwiseReports}</dd></div>
              <div><dt>{t('Language direction')}</dt><dd>{pilotMeta.direction}</dd></div>
            </dl>
          </div>
        </section>

        <section className="aventine-folio__analysis">
          <div className="container">
            <AventineBenchmarkCharts locale={locale} t={t} onSelect={inspectFromChart} selectedId={selectedId} />
          </div>
        </section>

        <AventineRecipeDetail
          headingRef={detailHeading}
          onSelect={setSelectedId}
          selected={selected}
        />

        <section className="aventine-folio__method">
          <div className="container evidence-split">
            <h2>{t('Decision contract')}</h2>
            <div>
              <p>{t('Recoverable translation failures retain 67% of the sample value. Unrecoverable, execution, alignment and repair failures score zero.')}</p>
              <p>{t('Eligible comparisons run in both A/B orders. Inconsistent judgments remain unresolved.')}</p>
              <div className="evidence-links">
                <ButtonLink href={selected.anchoredPlacement ? links.aventineAnchoredAggregate : links.aventinePilotAggregate} external>Inspect aggregate artifact</ButtonLink>
                <TextLink href={links.aventine} external>View Aventine source</TextLink>
                <TextLink href={links.aventineScoringRoadmap} external>Open scoring roadmap</TextLink>
                <TextLink href={sitePath('roadmap/')}>Roadmap</TextLink>
              </div>
            </div>
          </div>
        </section>
      </div>
    </SiteShell>
  )
}
