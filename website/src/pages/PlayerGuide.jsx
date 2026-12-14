import { useState } from 'react'
import { ButtonLink, TextLink } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { links, sitePath } from '../site'
import { pilotMeta } from '../aventinePilotData'
import { copyText } from './codexPrompt'

export function AgentIntroduction() {
  const { t } = useI18n()
  const [result, setResult] = useState('idle')
  const request = t('Check my Victoria 3 mod for updates. Which translations can I reuse? Show me what needs translating before making any paid calls.')
  async function copyRequest() {
    try {
      await copyText(request)
      setResult('copied')
    } catch {
      setResult('manual')
    }
  }
  return (
    <section className="player-agent" id="agent">
      <div className="container">
        <div>
          <h2>{t('Ask in your own words')}</h2>
          <p>{t('Give Codex or Claude Code your mod folder and target language. The agent can inspect the files and prepare a plan. You decide when to pay for translation or install the result.')}</p>
          <ButtonLink href={sitePath('codex/')}>Use with an AI Agent</ButtonLink>
        </div>
        <div className="request-slip">
          <small>Codex / Claude Code</small>
          <blockquote>{request}</blockquote>
          <button onClick={copyRequest} aria-live="polite">
            {result === 'copied' ? t('Copied') : result === 'manual' ? t('Copy the text manually') : t('Copy request')}
          </button>
        </div>
      </div>
    </section>
  )
}

export function Comparison() {
  const { t } = useI18n()
  const reasons = [
    [t('Paradox syntax'), t('Remis identifies keys and checks the translated text for missing variables and broken formatting tags.')],
    [t('Terms and context'), t('Select a glossary and a Project Archive release so the model can follow names and storylines across files.')],
    [t('Review and reuse'), t('Compare the source, AI draft and final text side by side. Keep approved translations for the next update.')],
  ]
  return (
    <section className="comparison">
      <div className="container">
        <div>
          <h2>{t('Why use Remis instead of pasting text into a translator?')}</h2>
          <p>{t('With Google Translate or a ChatGPT conversation, you choose which lines to copy, supply the background and check the result. Remis handles that work across the project.')}</p>
          <TextLink href={sitePath('guide/')}>Open the beginner guide</TextLink>
        </div>
        <dl>{reasons.map(([title, body]) => (
          <div key={title}><dt>{title}</dt><dd>{body}</dd></div>
        ))}</dl>
      </div>
    </section>
  )
}

export function EngineeringLinks() {
  const { t } = useI18n()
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
            <small>Aventine · {pilotMeta.updated}</small>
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
