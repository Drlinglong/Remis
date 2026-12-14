import { ButtonLink, SiteShell, TextLink } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { links, sitePath } from '../site'
import { Atlas } from './Atlas'
import monogram from '../../../scripts/react-ui/public/Project Remis.png'
import { opening } from './vic3Entries'
import './folio.css'
import { VictoriaDemo } from './VictoriaDemo'
import { AgentIntroduction, Comparison, EngineeringLinks } from './PlayerGuide'
import { Workflows } from './WorkflowShowcase'
import './home.css'
import './home-motion.css'

const icons = import.meta.glob('../../../docs/assets/games/*.jpg', { eager: true, import: 'default' })
const games = [
  ['Victoria 3', '维多利亚 3'],
  ['Stellaris', '群星'],
  ['Crusader Kings III', '十字军之王 III'],
  ['Hearts of Iron IV', '钢铁雄心 IV'],
  ['Europa Universalis IV', '欧陆风云 IV'],
  ['Europa Universalis V', '欧陆风云 V'],
  ['Surviving Mars: Relaunched', '火星求生：重制版'],
  ['Probably Stolen', '深空当铺'],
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
                <span>
                  {locale === 'zh' ? chinese : name}
                  {preview && <small>{t('Preview release')}</small>}
                  {name === 'Probably Stolen' && <small><a href="#stolen">{t('Glossary · Dev import')}</a></small>}
                </span>
              </li>
            )
          })}
        </ul>
      </div>
    </section>
  )
}

function BilingualFolio() {
  const { t } = useI18n()
  return (
    <a href="#example" className="folio" aria-label={t('Explore the Victoria 3 demo')}>
      {['zh', 'en'].map(lang => (
        <div className={'leaf leaf--' + lang} key={lang}>
          <div className="leaf-heading">
            <span>{lang === 'zh' ? t('Chinese source') : t('English translation')}</span>
            <small>{lang === 'zh' ? 'ZH' : 'EN'}</small>
          </div>
          <strong lang={lang}>{opening[lang].title}</strong>
          <p lang={lang}>{opening[lang].description}</p>
          <div className="leaf-foot">
            <code>{opening.key}</code><span>VICTORIA 3</span>
          </div>
        </div>
      ))}
      <img className="seal" src={monogram} alt="" />
    </a>
  )
}

function Introduction() {
  const { t } = useI18n()
  return (
    <section className="frontispiece">
      <Atlas />
      <div className="container cover">
        <div className="cover-text">
          <span className="imprint">{t('Free and open source for Windows')}</span>
          <h1>{t('AI localization for game mods')}</h1>
          <p>{t('Remis translates files in batches, uses your glossary and checks game variables. Reuse previous translations and see what changed with each update.')}</p>
          <div className="cover-actions">
            <ButtonLink href={links.releases} external>Download for Windows</ButtonLink>
            <ButtonLink href={sitePath('codex/')} tone="agent">Use with an AI Agent</ButtonLink>
          </div>
          <TextLink href="#example">Explore the Victoria 3 demo</TextLink>
        </div>
        <BilingualFolio />
      </div>
    </section>
  )
}

export function HomePage() {
  return (
    <SiteShell activePage="home" theme="atlas">
      <Introduction />
      <GameIndex />
      <VictoriaDemo />
      <AgentIntroduction />
      <Comparison />
      <Workflows />
      <EngineeringLinks />
    </SiteShell>
  )
}
