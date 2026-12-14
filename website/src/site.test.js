import { describe, expect, it } from 'vitest'
import {
  agentMilestones,
  aventineEvidence,
  aventineProofPoints,
  aventineRanking,
  aventineRecipeStages,
  links,
  navigationHref,
  pageFromPath,
  productLayers,
  roadmapPhases,
  SITE_BASE,
  sitePath,
  workflowDiagrams,
  pages,
} from './site'

describe('pageFromPath', () => {
  it.each([
    ['/Remis/', 'home'],
    ['/Remis/index.html', 'home'],
    ['/Remis/engineering/', 'engineering'],
    ['/Remis/engineering/aventine/', 'aventine'],
    ['/Remis/guide/index.html', 'guide'],
    ['/Remis/guide/missing', 'notFound'],
    ['/Remis/aventine/', 'aventine'],
    ['/Remis/codex/', 'codex'],
    ['/Remis/features/', 'features'],
    ['/Remis/guide/', 'guide'],
    ['/Remis/roadmap/', 'roadmap'],
    ['/Remis/not-a-page/', 'notFound'],
  ])('maps %s to %s', (path, page) => {
    expect(pageFromPath(path, SITE_BASE)).toBe(page)
  })
})

describe('Codex product entry', () => {
  it('publishes a dedicated product route without replacing the main product identity', () => {
    expect(pages.find((page) => page.key === 'codex')).toMatchObject({
      label: 'Use with an AI Agent',
      path: 'codex/',
    })
    expect(pages[0].key).toBe('home')
  })

  it('links developer resources to the durable main branch', () => {
    expect(links.agentQuickstart).toBe(
      'https://github.com/Drlinglong/Remis/blob/main/docs/en/developer/agent-api-quickstart.md',
    )
    expect(links.agentSkill).toBe(
      'https://github.com/Drlinglong/Remis/tree/main/.agents/skills/remis-agent',
    )
    expect(links.archiveGuideEn).toContain('/docs/en/user-guides/project-archive.md')
    expect(links.archiveGuideZh).toContain('/docs/zh/user-guides/mod-archive.md')
  })
})

describe('public evidence and navigation', () => {
  it('links the workflows to the operator and user guides', () => {
    expect(links.batchGuide).toContain('/.agents/skills/remis-native-batch/SKILL.md')
    expect(links.glossaryGuide).toContain('/user-guides/glossary.md')
    expect(links.stolenGuide).toContain('/user-guides/probably-stolen.md')
  })

  it('routes Aventine navigation to the standalone benchmark site', () => {
    const aventinePage = pages.find((page) => page.key === 'aventine')

    expect(links.aventineSite).toBe('https://drlinglong.github.io/remis-aventine/')
    expect(navigationHref(aventinePage)).toBe(links.aventineSite)
  })
})

describe('roadmap content', () => {
  it('labels every future-facing claim with a delivery status', () => {
    expect(roadmapPhases.every((phase) => phase.status && phase.version)).toBe(true)
  })

  it('links distinct milestones in publication order, including the Agent preview before stable', () => {
    const versions = roadmapPhases.map(({ version }) => version)
    const dates = roadmapPhases.map(({ date }) => Date.parse(date))
    expect(dates).toEqual([...dates].sort((a, b) => a - b))
    expect(new Set(versions).size).toBe(versions.length)
    expect(versions).toEqual(expect.arrayContaining(['v1.0.0', 'v2.0.0', 'v3.0.0', 'v3.4.0', 'v3.5.0']))
    for (const patch of ['v3.0.5', 'v3.0.6', 'v3.6.1']) expect(versions).not.toContain(patch)
    const preview = versions.indexOf('v3.1.7-agent-preview.1')
    expect(roadmapPhases[preview].status).toBe('Preview release')
    expect(preview).toBeLessThan(versions.indexOf('v3.2.0'))
    expect(roadmapPhases[versions.indexOf('v3.2.0')].status).toBe('Shipped')
  })
})

describe('product positioning content', () => {
  it('labels every product layer with a delivery status', () => {
    expect(productLayers.map((layer) => layer.status)).toEqual([
      'Shipped',
      'Shipped',
      'Shipped',
    ])
  })

  it('documents every workflow with its trust-boundary questions', () => {
    expect(workflowDiagrams).toHaveLength(3)
    expect(workflowDiagrams.every((workflow) => (
      workflow.asset
      && workflow.input
      && workflow.state
      && workflow.model
      && workflow.recovery
    ))).toBe(true)
  })

  it('publishes the Agent delivery and Aventine evidence contracts', () => {
    expect(agentMilestones).toHaveLength(4)
    expect(aventineProofPoints).toHaveLength(4)
    expect(aventineRecipeStages).toHaveLength(3)
    expect(aventineRanking[0]).toMatchObject({
      recipe: 'Qwen 3.6 27B Q4_K_M',
      result: 'Champion',
    })
    expect(aventineEvidence).toHaveLength(4)
  })
})

describe('localized page navigation', () => {
  it('carries an explicit language to Agent pages without changing assets or leaking other params', () => {
    expect(sitePath('codex/#batch', '?lang=zh-CN&ref=home')).toMatch(/codex\/\?lang=zh#batch$/)
    expect(sitePath('assets/review-zh.png', '?lang=zh')).not.toContain('?')
    expect(sitePath('features/#incremental', '?lang=pl')).toMatch(/features\/\?lang=pl#incremental$/)
    expect(sitePath('guide/', '?lang=unknown')).not.toContain('?')
  })
})
