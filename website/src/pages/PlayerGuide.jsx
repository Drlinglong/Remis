import { useState } from 'react'
import { ButtonLink, TextLink } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { links, sitePath } from '../site'
import { formatPilotDate, pilotMeta } from '../aventinePilotData'
import { copyText } from './codexPrompt'
import './player-guide.css'

function AgentRequest({ request }) {
  const { t } = useI18n()
  const [result, setResult] = useState('idle')

  async function copyRequest() {
    try {
      await copyText(request)
      setResult('copied')
    } catch {
      setResult('manual')
    }
  }

  return (
    <div className="agent-request">
      <blockquote>{request}</blockquote>
      <div className="agent-request-actions">
        <button type="button" onClick={copyRequest}>{t('Copy request')}</button>
        <span role="status">
          {result === 'copied' && t('Copied')}
          {result === 'manual' && t('Copy the text manually')}
        </span>
      </div>
    </div>
  )
}

export function AgentIntroduction() {
  const { t } = useI18n()
  const [selected, setSelected] = useState('update')
  const requests = {
    update: {
      label: t('Check an update'),
      prompt: t('Check my Victoria 3 mod for updates. Which translations can I reuse? Show me what needs translating before making any paid calls.'),
    },
    start: {
      label: t('Prepare a translation'),
      prompt: t('Inspect this Stellaris mod folder and prepare a French translation project. Show me which files contain localizable text before making any paid calls.'),
    },
    review: {
      label: t('Review a draft'),
      prompt: t('Check this draft for missing variables and broken formatting. Show me the affected entries and leave the files unchanged.'),
    },
  }

  return (
    <section className="player-agent" id="agent" aria-labelledby="agent-guide-title">
      <div className="container player-guide-layout">
        <div>
          <h2 id="agent-guide-title">{t('Ask in your own words')}</h2>
          <p>{t('Give Codex or Claude Code your mod folder and target language. The agent can inspect the files and prepare a plan. You decide when to pay for translation or install the result.')}</p>
          <ButtonLink href={sitePath('codex/')}>Use with an AI Agent</ButtonLink>
        </div>
        <div className="agent-notebook">
          <p className="agent-notebook-title">Codex / Claude Code</p>
          <div className="agent-task-picker">
            {Object.entries(requests).map(([task, { label }]) => (
              <button key={task} type="button" aria-pressed={selected === task} onClick={() => setSelected(task)}>
                {label}
              </button>
            ))}
          </div>
          <AgentRequest key={requests[selected].prompt} request={requests[selected].prompt} />
        </div>
      </div>
    </section>
  )
}

export function Comparison() {
  const { t } = useI18n()
  const examples = [
    {
      label: t('Paradox syntax'),
      manual: t('Check each pasted line for missing variables and formatting tags.'),
      project: t('Flag a missing $COUNTRY$ variable in the validation results.'),
    },
    {
      label: t('Terms and context'),
      manual: t('Repeat character names and terminology in each new chat.'),
      project: t('Use the same glossary and prior release across related events.'),
    },
    {
      label: t('Review and reuse'),
      manual: t('Compare the old and new files to find lines to translate again.'),
      project: t('Reuse approved lines and review what changed in the update.'),
    },
  ]
  return (
    <section className="comparison" aria-labelledby="player-comparison-title">
      <div className="container player-guide-layout">
        <div>
          <h2 id="player-comparison-title">{t('Why use Remis instead of pasting text into a translator?')}</h2>
          <p>{t('With Google Translate or a ChatGPT conversation, you choose which lines to copy, supply the background and check the result. Remis handles that work across the project.')}</p>
          <TextLink href={sitePath('guide/')}>Open the beginner guide</TextLink>
        </div>
        <table className="player-comparison" aria-labelledby="player-comparison-title">
          <thead>
            <tr>
              <td />
              <th scope="col">{t('Pasting text')}</th>
              <th scope="col">Remis</th>
            </tr>
          </thead>
          <tbody>
            {examples.map(({ label, manual, project }) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                <td>{manual}</td>
                <td>{project}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export function EngineeringLinks() {
  const { t, locale } = useI18n()
  return (
    <section className="engineering-links">
      <div className="container">
        <div>
          <span className="imprint">{t('Built by Linglong')} · Python · FastAPI · React · Tauri</span>
          <h2>{t('Engineering behind Remis')}</h2>
          <p>{t('Trace a translation from context retrieval to validation and recovery. Inspect the code or explore the Aventine translation benchmark.')}</p>
        </div>
        <div>
          <div className="pilot">
            <small>Aventine · <time dateTime={pilotMeta.updated}>{formatPilotDate(locale)}</time></small>
            <dl>
              <div><dt>{t('Model configurations')}</dt><dd>{pilotMeta.recipes}</dd></div>
              <div><dt>{t('Format checks per configuration')}</dt><dd>{pilotMeta.hardTasksPerRecipe}</dd></div>
              <div><dt>{t('Pairwise reports')}</dt><dd>{pilotMeta.pairwiseReports}</dd></div>
            </dl>
          </div>
          <TextLink href={sitePath('engineering/')}>AI Engineering</TextLink>
          <TextLink href={links.aventineSite} external>Aventine</TextLink>
          <TextLink href={links.github} external>Source code</TextLink>
        </div>
      </div>
    </section>
  )
}
