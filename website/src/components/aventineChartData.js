import { pilotRecipes } from '../aventinePilotData'

export const speedRanking = [...pilotRecipes].sort((left, right) => right.tasksPerHour - left.tasksPerHour)
export const costRanking = [...pilotRecipes].sort((left, right) => {
  if (left.costKind === 'local-hardware') return 1
  if (right.costKind === 'local-hardware') return -1
  return (left.costPer100 ?? 0) - (right.costPer100 ?? 0)
})

export const plottedRecipes = pilotRecipes.filter((recipe) => recipe.costKind !== 'local-hardware')
export const costTicks = [0, 0.5, 1, 1.5, 2]
export const scoreTicks = [50, 60, 70, 80, 90]

export function formatCost(recipe, { locale, t, per100 = false }) {
  if (recipe.costKind === 'local-hardware') return t('Local GPU')
  if (recipe.costUsd === null) return t('Free tier')
  const precision = per100 ? 3 : 5
  return new Intl.NumberFormat(locale, {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: precision,
    maximumFractionDigits: precision,
  }).format(per100 ? recipe.costPer100 : recipe.costUsd)
}

export function getParetoFrontier(recipes) {
  const ranking = recipes
    .filter((recipe) => recipe.costKind !== 'local-hardware')
    .sort((left, right) => {
      const costDelta = (left.costPer100 ?? 0) - (right.costPer100 ?? 0)
      return costDelta || right.score - left.score
    })
  let bestScore = -Infinity
  return ranking.filter((recipe) => {
    if (recipe.score <= bestScore) return false
    bestScore = recipe.score
    return true
  })
}

export function scatterPosition(recipe) {
  return {
    x: 100 * (recipe.costPer100 ?? 0) / costTicks.at(-1),
    y: 100 * (recipe.score - scoreTicks[0]) / (scoreTicks.at(-1) - scoreTicks[0]),
  }
}
