import { normalizeLocale } from './i18n/locales'

export const SITE_BASE = '/Remis/'
const agentPreviewTag = 'v3.7.0-agent-preview.1'

export const links = {
  batchGuide: 'https://github.com/Drlinglong/Remis/blob/main/.agents/skills/remis-native-batch/SKILL.md',
  glossaryGuideEn: 'https://github.com/Drlinglong/Remis/blob/main/docs/en/glossary/overview.md',
  stolenGuideEn: 'https://github.com/Drlinglong/Remis/blob/main/.agents/skills/remis-agent/references/probably-stolen.md',
  glossaryGuide: 'https://github.com/Drlinglong/Remis/blob/main/docs/zh/user-guides/glossary.md',
  stolenGuide: 'https://github.com/Drlinglong/Remis/blob/main/docs/zh/user-guides/probably-stolen.md',
  github: 'https://github.com/Drlinglong/Remis',
  aventine: 'https://github.com/Drlinglong/remis-aventine',
  aventineSite: 'https://drlinglong.github.io/remis-aventine/',
  aventinePilotAggregate: 'https://github.com/Drlinglong/Remis/blob/main/website/src/aventinePilotAggregate.json',
  aventineAnchoredAggregate: 'https://github.com/Drlinglong/Remis/blob/main/website/src/aventineAnchoredPlacement.json',
  aventineScoringRoadmap: 'https://github.com/Drlinglong/remis-aventine/issues/6',
  aventineTournament: 'https://github.com/Drlinglong/remis-aventine/blob/main/docs/zh/developer/first_remis_tournament_2026-07-16.md',
  aventineJudgeComparison: 'https://github.com/Drlinglong/remis-aventine/blob/main/docs/zh/developer/judge_provider_comparison_2026-07-15.md',
  releases: 'https://github.com/Drlinglong/Remis/releases/latest',
  agentPreview: `https://github.com/Drlinglong/Remis/releases/tag/${agentPreviewTag}`,
  vic3PreviewGuide: `https://github.com/Drlinglong/Remis/blob/${agentPreviewTag}/docs/zh/user-guides/vic3-preview.md`,
  newIssue: 'https://github.com/Drlinglong/Remis/issues/new',
  issue132: 'https://github.com/Drlinglong/Remis/issues/132',
  discussions: 'https://github.com/Drlinglong/Remis/discussions',
  documentation: 'https://github.com/Drlinglong/Remis/tree/main/docs',
  architecture: 'https://github.com/Drlinglong/Remis/blob/main/docs/en/developer/architecture.md',
  archiveGuideEn: 'https://github.com/Drlinglong/Remis/blob/main/docs/en/user-guides/project-archive.md',
  archiveGuideZh: 'https://github.com/Drlinglong/Remis/blob/main/docs/zh/user-guides/mod-archive.md',
  agentQuickstart: 'https://github.com/Drlinglong/Remis/blob/main/docs/en/developer/agent-api-quickstart.md',
  agentSkill: 'https://github.com/Drlinglong/Remis/tree/main/.agents/skills/remis-agent',
  agentApi: 'http://127.0.0.1:1453/docs',
  codex: 'https://chatgpt.com/codex',
}

export const pages = [
  { key: 'home', label: 'Product', path: '' },
  { key: 'features', label: 'Features', path: 'features/' },
  { key: 'codex', label: 'Use with an AI Agent', path: 'codex/' },
  { key: 'engineering', label: 'AI Engineering', path: 'engineering/' },
  { key: 'aventine', label: 'Aventine', href: links.aventineSite },
  { key: 'guide', label: 'Beginner Guide', path: 'guide/' },
  { key: 'roadmap', label: 'Roadmap', path: 'roadmap/' },
]

export function sitePath(path = '', search = globalThis.location?.search) {
  const base = import.meta.env?.BASE_URL ?? SITE_BASE
  const locale = normalizeLocale(new URLSearchParams(search).get('lang'))
  if (!locale || path.startsWith('assets/')) return base + path
  const [route, hash] = path.split('#')
  return base + route + '?lang=' + locale + (hash ? '#' + hash : '')
}

export function navigationHref(page) {
  return page.href ?? sitePath(page.path)
}

export function assetPath(fileName) {
  return sitePath(`assets/${fileName}`)
}

export function pageFromPath(pathname, base = SITE_BASE) {
  const normalizedBase = base.endsWith('/') ? base : `${base}/`
  const relative = pathname.startsWith(normalizedBase)
    ? pathname.slice(normalizedBase.length)
    : pathname.replace(/^\//, '')
  const route = relative.replace(/(?:^|\/)index\.html$/, '').replace(/\/$/, '')
  if (route === 'engineering/aventine') return 'aventine'
  const segment = route

  if (segment === 'features') return 'features'
  if (segment === 'engineering') return 'engineering'
  if (segment === 'aventine') return 'aventine'
  if (segment === 'codex') return 'codex'
  if (segment === 'guide') return 'guide'
  if (segment === 'roadmap') return 'roadmap'
  if (segment === '404.html') return 'notFound'
  return segment === '' || segment === 'index.html' ? 'home' : 'notFound'
}

export const pipeline = [
  { index: '01', name: 'Parse', detail: 'Preserve Paradox keys, variables, tags, and encoding.' },
  { index: '02', name: 'Retrieve', detail: 'Assemble glossary terms and domain context for each batch.' },
  { index: '03', name: 'Generate', detail: 'Call cloud or local models behind a provider abstraction.' },
  { index: '04', name: 'Validate', detail: 'Check structured output and game-specific formatting rules.' },
  { index: '05', name: 'Repair', detail: 'Retry failed batches and run bounded reflection-based fixes.' },
  { index: '06', name: 'Review', detail: 'Keep a human proofreading gate before final deployment.' },
]

export const productLayers = [
  {
    index: '01',
    eyebrow: 'CORE WORKFLOW',
    status: 'Shipped',
    title: 'A governed localization pipeline',
    body: 'Parsing, context assembly, generation, validation, repair, proofreading, and deployment already run as visible product stages.',
    code: 'parse → retrieve → generate → validate → repair → review',
  },
  {
    index: '02',
    eyebrow: 'KNOWLEDGE LAYER',
    status: 'Shipped',
    title: 'A contextual Copilot that knows where you are',
    body: 'The assistant receives the current route and page context, then chooses bounded read tools for product-specific answers.',
    code: 'observe → retrieve → explain → hand off',
  },
  {
    index: '03',
    eyebrow: 'AUTOMATION LAYER',
    status: 'Shipped',
    title: 'Approval-gated agents over native workflows',
    body: 'PydanticAI plans typed localization work, Remis validates every tool and argument, and the user approves the workflow inline before execution.',
    code: 'plan → preview → approve → execute',
  },
]

export const workflowDiagrams = [
  {
    index: '01',
    eyebrow: 'SHIPPED WORKFLOW',
    title: 'Project management keeps the whole localization system legible.',
    asset: 'project-management-workflow.svg',
    alt: 'Animated Remis project management workflow connecting project files, assets, AI services, and the central project workspace',
    input: 'A Paradox mod folder, game profile, target language, glossary bindings, and project settings.',
    state: 'Project metadata, task status, file mappings, generated assets, and deployment state.',
    model: 'AI providers participate through explicit translation and analysis tasks rather than owning the project lifecycle.',
    recovery: 'The workspace preserves task state and exposes incomplete or failed work for retry, inspection, or manual continuation.',
  },
  {
    index: '02',
    eyebrow: 'SHIPPED WORKFLOW',
    title: 'Incremental updates reuse verified work before spending another model call.',
    asset: 'incremental-update-workflow.svg',
    alt: 'Animated Remis incremental update workflow comparing source changes, translation memory, and model generation',
    input: 'A changed source mod plus an earlier translated project and its stored translation history.',
    state: 'Source identity, reusable translations, changed entries, unmatched entries, and validation outcomes.',
    model: 'The model receives only entries that cannot be safely reused, together with glossary and project context.',
    recovery: 'Ambiguous matches and failed generations remain visible for retranslation or proofreading instead of silently overwriting prior work.',
  },
  {
    index: '03',
    eyebrow: 'AGENTIC WORKFLOW',
    title: 'Smart repair closes a bounded diagnose, patch, and verify loop.',
    asset: 'agentic-repair-workflow.svg',
    alt: 'Animated Remis agentic repair workflow showing diagnostics, context assembly, repair proposals, tests, and a verification feedback loop',
    input: 'Broken localization entries, validator diagnostics, source text, glossary terms, and relevant project context.',
    state: 'The original failure, diagnostic evidence, repair attempts, validator results, and review-ready output.',
    model: 'The repair agent proposes a constrained patch from a prepared context pack. It does not receive unrestricted filesystem authority.',
    recovery: 'Every proposal is revalidated. Failed attempts loop back with diagnostics; unresolved cases stop for human review.',
  },
]

export const shippedCapabilities = [
  {
    title: 'Context-aware generation',
    label: 'Shipped',
    body: 'Glossary term extraction and prompt injection add domain context without hiding where the context came from.',
    code: 'extract → assemble → inject',
  },
  {
    title: 'Structured output contracts',
    label: 'Shipped',
    body: 'Responses pass through JSON recovery and Pydantic validation before they can enter the localization pipeline.',
    code: 'parse → type-check → reject',
  },
  {
    title: 'Retry and repair loops',
    label: 'Shipped',
    body: 'Failed batches retry with diagnostics. The repair agent remains bounded by validators and source-aware constraints.',
    code: 'diagnose → repair → revalidate',
  },
  {
    title: 'Human review and history',
    label: 'Shipped',
    body: 'Side-by-side proofreading, archives, and incremental reuse keep model output inspectable and reversible.',
    code: 'draft → compare → approve',
  },
]

export const copilotLayers = [
  {
    eyebrow: 'READ-ONLY KNOWLEDGE LAYER',
    name: 'Contextual help and read tools',
    status: 'Shipped',
    description: 'The assistant receives the current route and page context, then chooses bounded read tools for product-specific answers.',
  },
  {
    eyebrow: 'SCHEMA-BOUND REASONING LAYER',
    name: 'PydanticAI Copilot',
    status: 'Shipped',
    description: 'PydanticAI produces typed help responses and localization workflow proposals. Unknown tools, invalid arguments, and free-form executable behaviour are rejected.',
  },
  {
    eyebrow: 'DETERMINISTIC EXECUTION LAYER',
    name: 'Remis workflow engine',
    status: 'Shipped',
    description: 'Owns validation, UI previews, confirmation gates, native handlers, logging, and every write to project or game directories.',
  },
]

export const agentMilestones = [
  {
    index: '01',
    title: 'A persistent Copilot surface',
    body: 'Sessions, a dedicated thread view, and a floating assistant make help continuous instead of resetting at every page.',
    evidence: 'sessions · floating widget · context budget',
  },
  {
    index: '02',
    title: 'Grounded in the live product',
    body: 'The assistant receives the current route and page context, then chooses bounded read tools for product-specific answers.',
    evidence: 'route context · read tools · packaged guides',
  },
  {
    index: '03',
    title: 'Structured work, approved inline',
    body: 'Translation requests become typed plans with visible steps. The user approves inside the conversation before Remis hands work to the native workflow.',
    evidence: 'PydanticAI · schema validation · approval gate',
  },
  {
    index: '04',
    title: 'Handoff that survives navigation',
    body: 'Workflow context and translation task state persist across the handoff, so the assistant can guide work without pretending it executed hidden actions.',
    evidence: 'session store · task handoff · regression tests',
  },
]

export const aventineProofPoints = [
  { value: '4', label: 'Real recipes', note: 'production-backed Remis artifacts in the first tournament' },
  { value: '7', label: 'Frozen cases', note: 'five translation cases and two repair cases under one contract' },
  { value: '42', label: 'Head-to-head matchups', note: 'hard-veto and position-consistent judge decisions' },
  { value: '48', label: 'Calibration cases', note: 'MQM, ACES, and Remis evidence across three judge providers' },
]

export const aventineRecipeStages = [
  {
    index: '01',
    eyebrow: 'RECIPE CONTRACT',
    title: 'The whole translation system enters the arena.',
    body: 'Provider, model revision, prompt, decoding, context, glossary, post-processing, repair, and validators are versioned as one recipe.',
    code: 'model + prompt + context + glossary + repair',
  },
  {
    index: '02',
    eyebrow: 'HARD VETO',
    title: 'Unsafe output cannot win on style points.',
    body: 'Execution, schema, and deterministic validator failures are resolved before an LLM judge sees eligible soft-quality comparisons.',
    code: 'execute → validate → veto',
  },
  {
    index: '03',
    eyebrow: 'CALIBRATED EVIDENCE',
    title: 'Human gold, metrics, and judges meet in one report.',
    body: 'MQM anchors, ACES contrastive cases, automatic metrics, and structured judges expose agreement, disagreement, and unresolved evidence.',
    code: 'gold ↔ metric ↔ judge',
  },
]

export const aventineRanking = [
  { rank: '01', recipe: 'Qwen 3.6 27B Q4_K_M', hardPass: '7/7', record: '15–1–2', unresolved: '3', result: 'Champion' },
  { rank: '02', recipe: 'Gemma 4 31B QAT Q4_0', hardPass: '7/7', record: '11–4–2', unresolved: '4', result: 'Runner-up' },
  { rank: '03', recipe: 'TranslateGemma 27B Instruct Q6_K', hardPass: '5/7', record: '4–7–2', unresolved: '6', result: 'Third' },
  { rank: '04', recipe: 'Nemotron Cascade 2 30B A3B Q4_K_M', hardPass: '1/7', record: '0–18–0', unresolved: '1', result: 'Fourth' },
]

export const aventineEvidence = [
  {
    index: '01',
    title: 'Hard validators keep authority.',
    body: 'The judge scores soft quality only. It cannot rescue structurally unsafe output.',
  },
  {
    index: '02',
    title: 'Position bias is measured, not ignored.',
    body: 'Eligible comparisons run in both A/B orders. Inconsistent judgments remain unresolved.',
  },
  {
    index: '03',
    title: 'Repair restraint is a first-class metric.',
    body: 'A recipe earns credit for fixing the error without rewriting text that was already correct.',
  },
  {
    index: '04',
    title: 'Infrastructure failures stay visible.',
    body: 'Malformed JSON, retry starvation, and request-budget exhaustion remain benchmark failures, not contestant losses.',
  },
]

export const benchmarkMetrics = [
  ['scan_precision', 'Are reported problems real?'],
  ['fix_success_rate', 'Does a repair pass validation?'],
  ['rescan_clear_rate', 'Does the issue stay gone after a rescan?'],
  ['manual_intervention_rate', 'How much repetitive work still reaches the user?'],
  ['cost_per_fixed_issue', 'What does one verified fix cost in time and tokens?'],
  ['time_to_clean_project', 'How long until the project reaches zero open issues?'],
]

export const guideSteps = [
  {
    number: '01',
    title: 'Install Remis',
    summary: 'Download the latest Windows installer from GitHub Releases. No command line and no Python setup are required.',
    action: 'Download the installer',
    href: links.releases,
  },
  {
    number: '02',
    title: 'Choose an AI provider',
    summary: 'Use Gemini, OpenAI, DeepSeek, OpenRouter, Ollama, LM Studio, or another supported endpoint. Your key stays on your machine.',
    action: 'Read provider setup',
    href: links.documentation,
  },
  {
    number: '03',
    title: 'Create a project',
    summary: 'Point Remis at the original mod folder, choose the game and target language, then let it map the localization files.',
    action: 'Open project documentation',
    href: links.documentation,
  },
  {
    number: '04',
    title: 'Translate and validate',
    summary: 'Remis sends text in batches, injects relevant terminology, validates the result, and reports anything that needs attention.',
    action: 'Understand the workflow',
    get href() { return sitePath('engineering/') },
  },
  {
    number: '05',
    title: 'Proofread and deploy',
    summary: 'Review source and translated text side by side. When you are satisfied, deploy the localization mod and enable it after the original mod in the launcher.',
    action: 'Read troubleshooting',
    href: links.documentation,
  },
]

export const guideQuestions = [
  {
    question: 'Do I need to know Python?',
    answer: 'No. Use the Windows installer and the guided desktop interface. The source code is there for contributors, not as an installation requirement.',
  },
  {
    question: 'Do I need an AI API key?',
    answer: 'Usually, yes. You can use a supported cloud provider or a compatible local model. Remis stores provider configuration locally.',
  },
  {
    question: 'Why does my translation not appear in game?',
    answer: 'The most common cause is fake localization in the original mod or the wrong launcher load order. The translated mod should load after the original mod.',
  },
  {
    question: 'Will Remis replace my existing translation?',
    answer: 'Incremental workflows are designed to preserve existing work and process new text. Always review the selected mode before starting a run.',
  },
]

export const roadmapPhases = [
  {
    version: 'v1.0.0',
    date: '2025-08-14',
    status: 'Shipped',
    title: 'Batch mod translation',
    summary: 'Remis could translate all localization files in a Paradox mod at once, with custom glossaries and original text as a fallback.',
  },
  {
    version: 'v1.1.0',
    date: '2025-10-06',
    status: 'Shipped',
    title: 'Portable command-line tool',
    summary: 'The portable Windows package launched without Python setup. Remis added Paradox syntax checks after translation and support for more AI services.',
  },
  {
    version: 'v1.2.0',
    date: '2025-10-21',
    status: 'Shipped',
    title: 'Structured translation output',
    summary: 'Remis began validating AI output as JSON and checking each game’s formatting tags. Glossaries and the mod cache moved to SQLite.',
  },
  {
    version: 'v2.0.0',
    date: '2026-01-04',
    status: 'Preview release',
    title: 'First desktop interface preview',
    summary: 'Remis’s first graphical desktop app shipped as a technical preview with a Windows installer, glossary management, and side-by-side translation review.',
  },
  {
    version: 'v3.0.0',
    date: '2026-04-24',
    status: 'Preview release',
    title: 'Project-based translation preview',
    summary: 'The 3.0 preview rebuilt the desktop workflow around projects, with guided first translations, change tracking, and incremental translation for mod updates.',
  },
  {
    version: 'v3.0.4',
    date: '2026-06-01',
    status: 'Shipped',
    title: 'Interface in 11 languages',
    summary: 'Remis expanded its desktop interface from three languages to eleven.',
  },
  {
    version: 'v3.0.7',
    date: '2026-07-20',
    status: 'Shipped',
    title: 'Neologism Tribunal',
    summary: 'Find new terms in a mod’s source text, review them alongside the original wording, and add approved terms to the project glossary.',
  },
  {
    version: 'v3.1.0',
    date: '2026-07-30',
    status: 'Shipped',
    title: 'Task Center and Model Arena',
    summary: 'Track long-running jobs across pages in Task Center. In Model Arena, compare models on your mod’s text and vote before seeing their names.',
  },
  {
    version: 'v3.1.1',
    date: '2026-08-01',
    status: 'Shipped',
    title: 'Steam Workshop release preparation',
    summary: 'Prepare a cover and preview your BBCode description for Steam Workshop. Save revisions and choose which versions to publish manually on Steam.',
  },
  {
    version: 'v3.1.7',
    date: '2026-08-28',
    status: 'Shipped',
    title: 'Official translation libraries',
    summary: 'Build reference libraries from supported Paradox games installed through Steam. Reuse official translations when the key, source text, and both languages match.',
  },
  {
    version: 'v3.1.7-agent-preview.1',
    date: '2026-08-30',
    status: 'Preview release',
    title: 'Plan a translation in chat',
    summary: 'Tell the built-in Copilot which mod to translate and into which languages. Review the plan and approve it before work begins.',
  },
  {
    version: 'v3.2.0',
    date: '2026-09-08',
    status: 'Shipped',
    title: 'Project Archive and Copilot',
    summary: 'Copilot joined the stable release. The archive links characters and events to their sources, giving translators context across files.',
  },
  {
    version: 'v3.2.1',
    date: '2026-09-25',
    status: 'Shipped',
    title: 'Surviving Mars mod localization',
    summary: 'Import mod archives for Surviving Mars and Surviving Mars: Relaunched. Export one multilingual package as a translation add-on or a complete mod copy.',
  },
  {
    version: 'v3.3.0',
    date: '2026-10-09',
    status: 'Shipped',
    title: 'Batch API',
    summary: 'An Agent can submit a batch to OpenAI or OpenRouter. Once the job ID is saved, you can shut down your PC and collect the results later.',
  },
  {
    version: 'v3.4.0',
    date: '2026-10-19',
    status: 'Shipped',
    title: 'Word order can change without breaking the formatting',
    summary: 'Independent variables and whole styled phrases can move with the translation. Remis still checks for missing variables, broken nesting and misplaced tags.',
  },
  {
    version: 'v3.5.0',
    date: '2026-11-25',
    status: 'Shipped',
    title: 'Built-in glossaries and shell language updates',
    summary: 'Surviving Mars and Probably Stolen now come with glossaries. Victoria 3 can reuse a verified translation when updating a mod that uses another language slot.',
  },
  {
    version: 'v3.6.0',
    date: '2026-12-11',
    status: 'Shipped',
    title: 'Basalt · Strata',
    summary: 'On supported hardware, run a local model with Basalt or Strata to translate mods on your own PC.',
  },
]
