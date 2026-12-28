import { useState } from 'react'
import { SiteShell, TextLink } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { links, sitePath } from '../site'
import { Atlas } from './Atlas'
import { BatchExample } from './WorkflowShowcase'
import { copyText, installPrompt } from './codexPrompt'
import './guides.css'

const agentTools = [
  ['Codex', 'openai.png'],
  ['Claude Code', 'anthropic.svg'],
  ['DeepSeek Harness', 'deepseek.png'],
  ['OpenClaw', 'openclaw.svg'],
  ['Cursor', 'cursor.svg'],
  ['Hermes', 'hermes-agent.png'],
  ['Antigravity', 'google.png'],
]

const examples = [
  ['Install Remis', 'Install Remis in this workspace and check that it is ready to use.', 'Remis is running. You can connect LM Studio or Ollama locally, or set a cloud API key in Remis Settings.'],
  ['Recover an interrupted job', 'Remis stopped halfway yesterday. Can you check what happened?', 'The provider timed out after file 16 of 24. Remis saved the job, so we can check the connection and resume.'],
  ['Prepare a translation', 'Inspect this Stellaris mod folder and prepare a French translation project. Show me which files contain localizable text before making any paid calls.', 'I found six localization files and prepared an import plan. The plan lists which files and glossary Remis would use.'],
  ['Review a draft', 'Check this draft for missing variables and broken formatting. Show me the affected entries and leave the files unchanged.', 'Validation found no errors and three wording warnings to review before export.'],
]

const capabilities = [
  ['Projects and file formats', 'Import a mod by copy or use its folder in place. Remis supports Paradox YML, Surviving Mars CSV and FPK preparation, and preview adapters for Project Zomboid JSON and limited Lua tables and RimWorld XML.'],
  ['Terms and context', 'Select a glossary and a Project Archive release so the model can follow names and storylines across files.'],
  ['Translate and validate', 'Remis sends text in batches, injects relevant terminology, validates the result, and reports anything that needs attention.'],
  ['Proofreading', 'Compare the source, AI draft and final text side by side. Keep approved translations for the next update.'],
]

const workflow = [
  ['Ask in your own words', 'Ask an agent to inspect your mod and show you a plan before starting the translation.'],
  ['Local Agent API', 'The agent sends the plan to Remis through the local API.'],
  ['Remis workflow engine', 'Remis sends text in batches, injects relevant terminology, validates the result, and reports anything that needs attention.'],
  ['Export and deployment', 'Preview and deploy a Paradox localization mod after approval. Project Zomboid and RimWorld packages are installed manually. Surviving Mars offers a language-table package or a full copy of the mod.'],
]

const boundaries = [
  'The Agent API is available only on this computer.',
  'Enter provider keys in Remis Settings.',
  'Approve paid translation and repairs before they start.',
  'Review export paths and approve writes before they happen.',
  'Preserve Paradox keys, variables, tags, and encoding.',
  'Find plans, approvals and recovery state in the local job records.',
  'Check the official GitHub release before starting work.',
]

function InstallPrompt() {
  const { t } = useI18n()
  const prompt = t(installPrompt)
  const [copyState, setCopyState] = useState('idle')

  async function handleCopy() {
    try {
      await copyText(prompt)
      setCopyState('copied')
    } catch {
      setCopyState('error')
    }
  }

  return (
    <div className="guide-prompt">
      <div className="guide-prompt__head">
        <h2 id="install-prompt">{t('Installation prompt')}</h2>
        <button type="button" onClick={handleCopy} aria-describedby="install-prompt">
          <span>{t('Copy request')}</span>
          <span aria-hidden="true">⧉</span>
        </button>
      </div>
      <pre><code>{prompt}</code></pre>
      <p className="guide-prompt__status" role="status">
        {copyState === 'copied' && t('Copied')}
        {copyState === 'error' && t('Copy the text manually')}
      </p>
    </div>
  )
}

function AgentIntroduction() {
  const { t } = useI18n()
  return (
    <>
      <section className="guide-cover guide-ink">
        <Atlas />
        <div className="container guide-cover__grid">
          <header>
            <h1>{t('Use with an AI Agent')}</h1>
            <p>{t('Give Codex or Claude Code your mod folder and target language. The agent can inspect the files and prepare a plan. You decide when to pay for translation or install the result.')}</p>
            <TextLink href="#examples">Example requests</TextLink>
          </header>
          <InstallPrompt />
        </div>
      </section>
      <section className="guide-tool-strip" aria-labelledby="compatible-tools">
        <div className="container">
          <h2 id="compatible-tools">{t('Compatible AI tools')}</h2>
          <ul>
            {agentTools.map(([name, icon]) => (
              <li key={name}><img src={sitePath('assets/vendors/' + icon)} alt="" /><strong>{name}</strong></li>
            ))}
          </ul>
        </div>
      </section>
    </>
  )
}

function AgentExamples() {
  const { t } = useI18n()
  return (
    <section className="guide-chapter" id="examples">
      <div className="container">
        <h2>{t('Example requests')}</h2>
        <div className="guide-examples">
          {examples.map(([title, request, reply]) => (
            <article key={title}>
              <h3>{t(title)}</h3>
              <blockquote><p>{t(request)}</p></blockquote>
              <div><strong>{t('Agent reply')}</strong><p>{t(reply)}</p></div>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}

function AgentCapabilities() {
  const { t, locale } = useI18n()
  return (
    <section className="guide-chapter guide-chapter--tinted">
      <div className="container">
        <h2>{t('What can an agent do?')}</h2>
        <div className="guide-capabilities">
          {capabilities.map(([title, description]) => (
            <article key={title}><h3>{t(title)}</h3><p>{t(description)}</p></article>
          ))}
        </div>
        <p>
          {t('An agent can import native CSV or supported managed text from Probably Stolen mods and prepare a standalone language pack to enable alongside the original mod.')}{' '}
          <TextLink href={locale === 'zh' ? links.stolenGuide : links.stolenGuideEn} external>Mod import guide</TextLink>
        </p>
      </div>
    </section>
  )
}

function AgentWorkflow() {
  const { t } = useI18n()
  return (
    <section className="guide-chapter guide-ink">
      <div className="container">
        <h2>{t('How Remis handles a request')}</h2>
        <ol className="guide-route">
          {workflow.map(([title, description], index) => (
            <li key={title}>
              <span aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>
              <h3>{t(title)}</h3>
              <p>{t(description)}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}

function AgentBoundaries() {
  const { t } = useI18n()
  return (
    <section className="guide-chapter">
      <div className="container guide-split">
        <h2>{t('Privacy and approvals')}</h2>
        <ul className="guide-boundaries">
          {boundaries.map((description) => <li key={description}>{t(description)}</li>)}
        </ul>
      </div>
    </section>
  )
}

function scrollToFragment(node) {
  if (node && `#${node.id}` === window.location.hash) node.scrollIntoView()
}

function DeveloperResources() {
  const { t } = useI18n()
  return (
    <section id="developers" ref={scrollToFragment} className="guide-chapter guide-ink">
      <div className="container guide-split">
        <h2>{t('Developer resources')}</h2>
        <div className="guide-resources">
          <TextLink href={links.agentSkill} external>Read the Agent Skill</TextLink>
          <TextLink href={links.agentQuickstart} external>Open API quickstart</TextLink>
          <TextLink href={links.agentApi}>Inspect local OpenAPI</TextLink>
        </div>
      </div>
    </section>
  )
}

export function CodexPage() {
  return (
    <SiteShell activePage="codex" theme="atlas">
      <div className="guide-edition">
        <AgentIntroduction />
        <BatchExample />
        <AgentExamples />
        <AgentCapabilities />
        <AgentWorkflow />
        <AgentBoundaries />
        <DeveloperResources />
      </div>
    </SiteShell>
  )
}
