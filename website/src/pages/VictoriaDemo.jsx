import { useRef, useState } from 'react'
import { useI18n } from '../i18n/context'
import { assetPath } from '../site'
import { demoEvents, excerpt, previewText } from './vic3Entries'
import './victoria.css'

function Highlighted({ text }) {
  return text.split(/(\[[^\]]+\]|#r |#!|\\n|\\")/g).map((part, index) => {
    if (index % 2 === 0) return part
    const kind = part[0] === '[' ? 'variable' : part[0] === '#' ? 'format' : 'escape'
    return <mark key={index} className={kind}>{part}</mark>
  })
}

function FileView({ item, language, full, label }) {
  const text = full ? item[language].text : excerpt(item[language].text, item.id)
  return (
    <section className="file-view">
      <h3>{label}</h3>
      <p lang={language}><code>{item.key}:0 </code>"<Highlighted text={text} />"</p>
    </section>
  )
}

function ReviewDialog() {
  const { locale, t } = useI18n()
  const viewer = useRef(null)
  const src = assetPath(locale === 'zh' ? 'review-zh.png' : 'review-en.png')
  return (
    <>
      <button className="review-link" onClick={() => viewer.current.showModal()}>
        {t('See the proofreading screen')} <span aria-hidden="true">↗</span>
      </button>
      <dialog ref={viewer} aria-label={t('Proofreading')} onClick={event => {
        if (event.target === event.currentTarget) viewer.current.close()
      }}>
        <form method="dialog"><button aria-label={t('Close preview')}>×</button></form>
        <img loading="lazy" src={src} alt={t('Proofreading')} />
      </dialog>
    </>
  )
}

function seekDemo(node) {
  if (node && window.location.hash === '#example') node.scrollIntoView({ behavior: 'instant' })
}

export function VictoriaDemo() {
  const { locale, t } = useI18n()
  const [item, setItem] = useState(demoEvents[0])
  const [full, setFull] = useState(false)
  const preview = previewText(full ? item.en.text : excerpt(item.en.text, item.id))
  return (
    <section className="vic-demo" id="example" ref={seekDemo}>
      <div className="container">
        <div className="folio-head">
          <div>
            <span className="imprint">Victoria 3 / {t('The Last Roman')}</span>
            <h2>{t('From a mod file to a line in the game')}</h2>
          </div>
          <ReviewDialog />
        </div>
        <div className="event-picker">
          {demoEvents.map(event => (
            <button key={event.id} aria-pressed={item.id === event.id} onClick={() => {
              setItem(event)
              setFull(false)
            }}>
              <span>0{event.id}</span> {event[locale === 'zh' ? 'zh' : 'en'].title}
            </button>
          ))}
          <button aria-expanded={full} aria-controls="entry" onClick={() => setFull(!full)}>
            {full ? t('Show excerpt') : t('Show full entry')} {full ? '−' : '+'}
          </button>
        </div>
        <div className="event-files" id="entry" key={item.id}>
          <FileView label={t('Chinese source')} item={item} language="zh" full={full} />
          <FileView label={t('English translation')} item={item} language="en" full={full} />
        </div>
        <aside className="event-result">
          <div>
            <h3>{t('Game preview')}</h3>
            <p>{item.id === 2
              ? t('The game fills in the country and character names. The color tags move with the title as the word order changes.')
              : t('Three highlighted terms share one color. The game supplies the country name and the file keeps the paragraph break.')}</p>
          </div>
          <blockquote key={preview} lang="en" aria-live="polite">
            {preview.split(/#r (.*?)#!/g).map((part, i) => i % 2 ? <strong key={i}>{part}</strong> : part)}
          </blockquote>
        </aside>
      </div>
    </section>
  )
}
