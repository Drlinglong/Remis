import { useRef, useState } from 'react'
import { ButtonLink, SiteShell, TextLink } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { assetPath, links, sitePath } from '../site'
import { Atlas } from './Atlas'
import { TranslationExample, Workflows } from './WorkflowShowcase'
import './home.css'

const icons = import.meta.glob('../../../docs/assets/games/*.jpg', { eager: true, import: 'default' })
const games = [
  ['Victoria 3', '维多利亚 3'],
  ['Stellaris', '群星'],
  ['Crusader Kings III', '十字军之王 III'],
  ['Hearts of Iron IV', '钢铁雄心 IV'],
  ['Europa Universalis IV', '欧陆风云 IV'],
  ['Europa Universalis V', '欧陆风云 V'],
  ['Surviving Mars: Relaunched', '火星求生：重制版'],
  ['RimWorld', '环世界', true],
  ['Project Zomboid', '僵尸毁灭工程', true],
]

function GameIndex() {
  const { locale, t } = useI18n()
  return (
    <section className="game-index">
      <div className="container">
        <h2>{t('Supported games')}</h2>
        <ul>
          {games.map(([name, chinese, preview]) => {
            const slug = name.toLowerCase().replaceAll(' ', '-').replace(':', '')
            return (
              <li key={name}>
                <img src={icons['../../../docs/assets/games/' + slug + '.jpg']} width="32" height="32" alt=""/>
                <span>{locale === 'zh' ? chinese : name}{preview && <small>{t('Preview release')}</small>}</span>
              </li>
            )
          })}
        </ul>
      </div>
    </section>
  )
}

function positionLens(event) {
  if (event.pointerType !== 'mouse') return
  const button = event.currentTarget
  const rect = button.getBoundingClientRect()
  button.style.setProperty('--x', (event.clientX - rect.left - button.clientLeft) + 'px')
  button.style.setProperty('--y', (event.clientY - rect.top - button.clientTop) + 'px')
}

function Gallery() {
  const { locale, t } = useI18n()
  const [active, setActive] = useState('review')
  const viewer = useRef(null)
  const screens = {
    review: t('Proofreading'),
    project: t('Project overview'),
    glossary: t('Glossary Manager'),
  }
  const src = assetPath(active + (locale === 'zh' ? '-zh.png' : '-en.png'))
  return (
    <figure className="screens">
      <button className="screen-zoom" onPointerMove={positionLens} onClick={() => viewer.current.showModal()} aria-label={t('Enlarge screenshot')}>
        <img key={src} src={src} width="1440" height="900" alt={screens[active]} fetchPriority="high" />
        <span className="enlarge" aria-hidden="true">⤢</span>
        <span className="loupe" aria-hidden="true"><img src={src} alt="" /></span>
      </button>
      <figcaption>
        {Object.entries(screens).map(([id, label]) => (
          <button key={id} aria-pressed={id === active} onClick={() => setActive(id)}>{label}</button>
        ))}
      </figcaption>
      <dialog ref={viewer} aria-label={screens[active]} onClick={event => {
        if (event.target === event.currentTarget) viewer.current.close()
      }}>
        <form method="dialog"><button aria-label={t('Close preview')}>×</button></form>
        <img src={src} alt={screens[active]} />
      </dialog>
    </figure>
  )
}

function Introduction() {
  const { t } = useI18n()
  return (
    <section className="frontispiece">
      <Atlas />
      <div className="container cover">
        <div className="cover-text">
          <h1><span>Remis</span>{t('Translate game mods')}</h1>
          <p>{t('Remis is a free, open-source Windows app. Import a mod, translate its text with AI, then check the translations side by side and export the language files.')}</p>
          <div className="cover-actions">
            <ButtonLink href={links.releases} external>Download for Windows</ButtonLink>
            <TextLink href="#example">See how it works</TextLink>
          </div>
        </div>
        <Gallery />
      </div>
    </section>
  )
}

export function HomePage() {
  const { t } = useI18n()
  return (
    <SiteShell activePage="home" theme="atlas">
      <Introduction />
      <GameIndex />
      <TranslationExample />
      <Workflows />
      <section className="first-project">
        <div className="container">
          <div>
            <h2>{t('Beginner Guide')}</h2>
            <p>{t('Projects stay on your PC. Choose a local model or send the text needed for translation to a cloud provider.')}</p>
          </div>
          <div className="cover-actions">
            <ButtonLink href={sitePath('guide/')}>Open the beginner guide</ButtonLink>
            <TextLink href={sitePath('codex/')}>Use with an AI Agent</TextLink>
          </div>
        </div>
      </section>
    </SiteShell>
  )
}
