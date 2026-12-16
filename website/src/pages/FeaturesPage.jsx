import { useEffect } from 'react'
import { ButtonLink, SiteShell, TextLink } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { links, sitePath } from '../site'
import './features.css'

const docs = links.github + '/blob/main/docs/'
const zhGuide = (page) => docs + 'zh/user-guides/' + page + '.md'
const enGuide = (page) => docs + 'en/user-guides/' + page + '.md'

export function FeaturesPage() {
  const { t, locale } = useI18n()
  const chinese = locale === 'zh'
  const features = [
    {
      id: 'projects',
      title: t('Projects and file formats'),
      summary: t('Import a mod by copy or use its folder in place. Remis supports Paradox YML, Surviving Mars CSV and FPK preparation, and preview adapters for Project Zomboid JSON and limited Lua tables and RimWorld XML.'),
      access: t('Desktop app'),
      href: zhGuide('multi-game-localization'),
    },
    {
      id: 'incremental',
      title: t('Incremental translation'),
      summary: t('Compare the updated source against a saved baseline. Reuse matching translations, translate new entries and flag edited source with existing human translations for review. Import existing translations to establish a baseline.'),
      access: t('Desktop and Agent'),
      href: chinese ? zhGuide('incremental-update') : enGuide('faq') + '#3-translation',
    },
    {
      id: 'glossary',
      title: t('Glossary Manager'),
      summary: t('Bind global, game and project glossaries with explicit precedence. Add terms manually or review suggestions in Neologism Tribunal. Local reference libraries can reuse exact official translations for supported games.'),
      access: t('Desktop app'),
      href: chinese ? links.glossaryGuide : links.glossaryGuideEn,
    },
    {
      id: 'review',
      title: t('Proofreading'),
      summary: t('Compare source and translation side by side, save targeted edits and inspect validation history. The Agent Workshop scans format errors and can run bounded repairs followed by validation.'),
      access: t('Desktop app'),
      href: chinese ? zhGuide('proofreading') : enGuide('how_the_factory_works'),
    },
    {
      id: 'batch',
      title: t('Batch API'),
      summary: t('Submit supported files with a frozen glossary to OpenAI or OpenRouter. The provider keeps running after it accepts the job and Remis saves the ID. Reopen Remis to collect and validate results before approving write-back.'),
      access: t('Agent workflow'),
      href: links.batchGuide,
    },
    {
      id: 'shell',
      title: t('Shell languages'),
      summary: t('Put an unsupported language into an existing game language slot. For example, let players choose English in the launcher to see Italian. Use a separate project for each shell language to keep reuse baselines distinct.'),
      access: t('Desktop and Agent'),
      href: chinese ? zhGuide('shell-languages') : enGuide('shell-languages'),
    },
    {
      id: 'archive',
      title: t('Project Archive'),
      summary: t('Build and publish versioned context from the source, including entities, events and terminology evidence. Start archive analysis in the desktop app. An Agent can read published releases.'),
      access: t('Desktop analysis and Agent reads'),
      href: chinese ? links.archiveGuideZh : links.archiveGuideEn,
    },
    {
      id: 'workshop',
      title: t('Steam Workshop'),
      summary: t('Draft multilingual descriptions, design covers and keep versions of publication assets in the desktop workspace. Direct Workshop upload is a development beta with runtime checks and explicit approval.'),
      access: t('Desktop app'),
      href: zhGuide('steam-workshop'),
    },
    {
      id: 'delivery',
      title: t('Export and deployment'),
      summary: t('Preview and deploy a Paradox localization mod after approval. Project Zomboid and RimWorld packages are installed manually. Surviving Mars offers a language-table package or a full copy of the mod.'),
      access: t('Desktop and Agent'),
      href: chinese ? zhGuide('one-click-deploy') : enGuide('how_the_factory_works'),
    },
    {
      id: 'operations',
      title: t('Task Center and Model Arena'),
      summary: t('Inspect persisted runs and item-level results in Task Center. Compare configured models anonymously on the same source sample in Model Arena.'),
      access: t('Desktop app'),
      href: chinese ? zhGuide('task-center') : links.documentation,
    },
  ]

  useEffect(() => {
    const id = window.location.hash.slice(1)
    document.getElementById(id)?.scrollIntoView()
  }, [])

  return (
    <SiteShell activePage="features" theme="atlas">
      <section className="features-hero">
        <div className="container features-hero__layout">
          <div>
            <span className="imprint">Remis / {t('Features')}</span>
            <h1>{t('A CAT workbench for game mods')}</h1>
            <p>{t('Manage translation memory, terminology, review and release in a local project. Choose the desktop workspace or use an AI agent to operate supported workflows.')}</p>
            <div className="hero-actions">
              <ButtonLink href={links.releases} external>Download the latest installer</ButtonLink>
              <TextLink href={sitePath('codex/')}>Use with an AI Agent</TextLink>
            </div>
          </div>
          <nav className="features-index" aria-label={t('Features')}>
            <ul>
              {features.map(({ id, title }, index) => (
                <li key={id}><a href={'#' + id}><small aria-hidden="true">{String(index + 1).padStart(2, '0')}</small>{title}<span aria-hidden="true">↓</span></a></li>
              ))}
            </ul>
          </nav>
        </div>
      </section>
      <div className="features-paper">
        <div className="container features-list">
          {features.map(({ id, title, summary, access, href }) => (
            <article id={id} className="feature-entry" key={id} aria-labelledby={id + '-title'}>
              <h2 id={id + '-title'}>{title}</h2>
              <div>
                <p className="feature-entry__access">{access}</p>
                <p className="feature-entry__summary">{summary}</p>
                <div className="feature-docs">
                  <TextLink href={href} external>Documentation</TextLink>
                  {id === 'projects' && (
                    <TextLink href={chinese ? links.stolenGuide : links.stolenGuideEn} external>
                      {chinese ? '深空当铺' : 'Probably Stolen'} · {t('Mod import guide')}
                    </TextLink>
                  )}
                  {id === 'review' && (
                    <TextLink href={links.vic3PreviewGuide} external>Victoria 3 preview guide (Chinese)</TextLink>
                  )}
                </div>
                {id === 'projects' && (
                  <p className="feature-entry__summary">
                    {t('In v3.7.0 Agent Preview, an agent can import native CSV or supported managed text from Probably Stolen mods and prepare a standalone language pack.')}{' '}
                    <TextLink href={links.agentPreview} external>Preview release</TextLink>
                  </p>
                )}
                {id === 'review' && (
                  <p className="feature-entry__summary">
                    {t('In v3.7.0 Agent Preview, read Victoria 3 translations with sample values in Proofreading and preview supported game or mod interfaces under Tools.')}{' '}
                    <TextLink href={links.agentPreview} external>Preview release</TextLink>
                  </p>
                )}
              </div>
            </article>
          ))}
        </div>
      </div>
    </SiteShell>
  )
}
