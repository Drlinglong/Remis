import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { loadMessages } from '../i18n/messages'
import { pilotRecipes } from '../aventinePilotData'
import { AventineBenchmarkCharts } from './AventineBenchmarkCharts'
import { getParetoFrontier, plottedRecipes, scatterPosition } from './aventineChartData'

async function renderCharts(locale = 'en') {
  const catalog = await loadMessages(locale)
  const t = (source) => catalog[source] ?? source
  return renderToStaticMarkup(
    <AventineBenchmarkCharts locale={locale} onSelect={() => {}} selectedId="gemini36" t={t} />,
  )
}

describe('Aventine benchmark charts', () => {
  it('localizes the chart measurements, including costs and unranked hardware', async () => {
    const markup = await renderCharts('zh')

    expect(markup).toContain('试验质量分')
    expect(markup).toContain('每 100 项任务成本')
    expect(markup).toContain('总耗时包含服务商排队和网络传输')
    expect(markup).toContain('本轮试验使用了部分服务商的免费额度')
    expect(markup).toContain('Qwen 3.7 Plus')
    expect(markup).toContain('TranslateGemma 27B · 本地 GPU')
    expect(markup).not.toContain('aria-label="TranslateGemma 27B')
    expect(markup).not.toContain('Quality versus cost')
  })

  it('keeps chart controls associated with the recipe and renders a versioned experiment', async () => {
    const markup = await renderCharts()

    expect(markup).toContain('aria-label="Quality versus cost"')
    expect(markup).toContain('class="aa-scatter__point"')
    expect(markup).toContain('aria-label="Model key"')
    expect(markup).toContain('aria-controls="recipe-results"')
    expect(markup).toContain('aria-pressed="true"')
    expect(markup).toContain('Gemini 3.6 Flash')
    expect(markup).toContain('preserveAspectRatio="none"')
    expect(markup).toContain('<polyline')
    expect(markup).toContain('Provisional placements use fixed anchors.')
  })

  it('uses the same linear coordinates for the visible observations and their Pareto frontier', () => {
    expect(plottedRecipes).toHaveLength(pilotRecipes.length - 1)
    expect(plottedRecipes.some((recipe) => recipe.costKind === 'local-hardware')).toBe(false)

    const frontier = getParetoFrontier(pilotRecipes)
    expect(frontier.map((recipe) => recipe.id)).toEqual(['gemma4', 'luna', 'deepseek', 'hy3', 'gemini36'])
    for (const recipe of plottedRecipes) {
      const { x, y } = scatterPosition(recipe)
      expect(x).toBeGreaterThanOrEqual(0)
      expect(x).toBeLessThanOrEqual(100)
      expect(y).toBeGreaterThanOrEqual(0)
      expect(y).toBeLessThanOrEqual(100)
    }
  })
})
