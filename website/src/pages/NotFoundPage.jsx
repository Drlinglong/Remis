import { Atlas } from './Atlas'
import { ButtonLink, SiteShell, TextLink } from '../components/SiteShell'
import { useI18n } from '../i18n/context'
import { sitePath } from '../site'

export function NotFoundPage() {
  const { t } = useI18n()
  return (
    <SiteShell activePage="notFound">
      <section className="lost-chart frontispiece">
        <Atlas />
        <div className="container">
          <span className="imprint">Remis / 404</span>
          <h1>{t('Page not found')}</h1>
          <div className="hero-actions">
            <ButtonLink href={sitePath()}>Return to Remis</ButtonLink>
            <TextLink href={sitePath('guide/')}>Open the beginner guide</TextLink>
          </div>
        </div>
      </section>
    </SiteShell>
  )
}
