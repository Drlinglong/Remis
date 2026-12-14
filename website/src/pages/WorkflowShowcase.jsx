import { useState } from 'react'
import { ButtonLink, TextLink } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { links, sitePath } from '../site'
import './showcase.css'

const lines = {
  en: ['The gates of ', ' are open.'],
  zh: ['', '的城门已经打开。'],
  ja: ['', 'の城門が開いた。'],
  de: ['Die Tore von ', ' sind offen.'],
  fr: ['Les portes de ', ' sont ouvertes.'],
  ru: ['Ворота города ', ' открыты.'],
  es: ['Las puertas de ', ' están abiertas.'],
  ko: ['', '의 성문이 열렸습니다.'],
  pl: ['Bramy miasta ', ' są otwarte.'],
  'pt-BR': ['Os portões de ', ' estão abertos.'],
  tr: ['', ' kapıları açıldı.'],
}

// The locale catalog loads after navigation, when the browser has already sought the fragment.
function focusBatchSection(node) {
  if (node && window.location.hash === '#batch') node.scrollIntoView({ behavior: 'instant' })
}

function SampleLine({ language }) {
  const [before, after] = lines[language]
  return <p lang={language}>{before}<code>$CITY$</code>{after}</p>
}

function TranslationExample() {
  const { locale, t, supportedLocales } = useI18n()
  const [choice, setChoice] = useState(null)
  const target = choice ?? (locale === 'en' ? 'zh' : locale)
  return (
    <figure className="sample">
      <figcaption><span>{t('Translation example')}</span> <code>city_gates_open</code></figcaption>
      <div><small>EN</small><SampleLine language="en" /></div>
      <div>
        <select value={target} onChange={e => setChoice(e.target.value)} aria-label={t('Translation example') + ' · ' + t('Select language')}>
          {supportedLocales.filter(l => l.code !== 'en').map(l =>
            <option key={l.code} value={l.code}>{l.label}</option>)}
        </select>
        <div aria-live="polite"><SampleLine language={target} /></div>
      </div>
    </figure>
  )
}

export function Landing() {
  const { t, locale } = useI18n()
  return (
    <section className="landing">
      <div className="container landing-layout">
        <div className="landing-copy">
          <span className="edition">REMIS / WINDOWS · AGPL-3.0</span>
          <h1>{t('Translate your mods with AI.')}</h1>
          <p>{t('Keep names consistent with glossaries, check game syntax and review every change before you export.')}</p>
          <div className="landing-actions">
            <ButtonLink href={links.releases} tone="accent" external>Download for Windows</ButtonLink>
            <ButtonLink href="#workflows" tone="dark">Explore workflows</ButtonLink>
          </div>
        </div>
        <TranslationExample key={locale} />
      </div>
    </section>
  )
}

export function BatchExample() {
  const { t } = useI18n()
  return (
    <section id="batch" ref={focusBatchSection} className="batch-example">
      <div className="container">
        <div>
          <span className="edition">{t('External agent · API only')}</span>
          <h2>OpenAI Batch</h2>
          <p>{t('After the provider accepts your job, you can turn off your PC. Retrieve and validate the results later through Remis.')}</p>
          <TextLink href={links.batchGuide} external>Read the Batch guide</TextLink>
        </div>
        <blockquote>
          <strong>{t('Ask Codex or Claude Code')}</strong>
          <p>{t('Check which Batch providers this Remis project supports. Show the files and terminology version you would use. Do not submit a paid job.')}</p>
        </blockquote>
      </div>
    </section>
  )
}

export function Workflows() {
  const { t, locale } = useI18n()
  return (
    <section className="workflows" id="workflows">
      <div className="container">
        <div className="workflow-heading">
          <h2>{t('Choose a workflow')}</h2>
          <TextLink href={sitePath('guide/')}>Open the beginner guide</TextLink>
        </div>
        <div className="workflow-list">
          <article>
            <span>01 / {t('Desktop app')}</span>
            <h3>{t('Game glossaries')}</h3>
            <p>{t('Browse and edit 851 Probably Stolen terms in eight languages in Glossary Manager. Mod import requires the development build and an external agent.')}</p>
            <footer>
              <TextLink href={locale === 'zh' ? links.glossaryGuide : links.glossaryGuideEn} external>Open the glossary guide</TextLink>
              <TextLink href={locale === 'zh' ? links.stolenGuide : links.stolenGuideEn} external>Mod import guide</TextLink>
            </footer>
          </article>
          <article>
            <span>02 / {t('External agent · API only')}</span>
            <h3>OpenAI Batch</h3>
            <p>{t('After the provider accepts your job, you can turn off your PC. Retrieve and validate the results later through Remis.')}</p>
            <footer><TextLink href={sitePath('codex/#batch')}>Ask Codex or Claude Code</TextLink></footer>
          </article>
          <article>
            <span>03 / {t('Desktop app')}</span>
            <h3>{t('Project Archive')}</h3>
            <p>{t('Reuse names, places and story events across updates with a versioned record of your sources.')}</p>
            <footer><TextLink href={locale === 'zh' ? links.archiveGuideZh : links.archiveGuideEn} external>Project Archive</TextLink></footer>
          </article>
        </div>
      </div>
    </section>
  )
}
