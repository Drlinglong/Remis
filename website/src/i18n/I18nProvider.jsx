import { useCallback, useEffect, useMemo, useState } from 'react'
import { I18nContext } from './context'
import { englishMessages, loadMessages } from './messages'
import { getInitialLocale, normalizeLocale, rememberLocale, supportedLocales } from './locales'
import { pageMetadata } from './metadata'

function updateMetadata(page, t) {
  const metadata = pageMetadata[page] ?? pageMetadata.notFound
  const title = page === 'home' || page === 'codex' ? 'Remis · ' + t(metadata.title) : t(metadata.title)
  const description = t(metadata.description)

  document.title = title
  document.querySelector('meta[name="description"]')?.setAttribute('content', description)
  document.querySelector('meta[property="og:title"]')?.setAttribute('content', title)
  document.querySelector('meta[property="og:description"]')?.setAttribute('content', description)
}

export function I18nProvider({ page, children }) {
  const [locale, setLocaleState] = useState(() => getInitialLocale({
    search: window.location.search,
    languages: navigator.languages?.length ? navigator.languages : [navigator.language],
  }))
  const [catalogState, setCatalogState] = useState(() => (
    locale === 'en'
      ? { locale: 'en', catalog: englishMessages }
      : { locale: null, catalog: englishMessages }
  ))

  const t = useCallback((source) => {
    if (import.meta.env.DEV) {
      window.__remisI18nKeys ??= new Set()
      window.__remisI18nKeys.add(source)
    }
    return catalogState.catalog[source] ?? englishMessages[source] ?? source
  }, [catalogState])

  const setLocale = useCallback((language) => {
    const normalized = normalizeLocale(language) ?? 'en'
    rememberLocale(normalized)
    const url = new URL(window.location.href)
    url.searchParams.set('lang', normalized)
    window.history.replaceState(window.history.state, '', `${url.pathname}${url.search}${url.hash}`)
    setLocaleState(normalized)
  }, [])

  useEffect(() => {
    let current = true
    loadMessages(locale)
      .then((catalog) => {
        if (current) setCatalogState({ locale, catalog })
      })
      .catch(() => {
        if (!current) return
        rememberLocale('en')
        setLocaleState('en')
        setCatalogState({ locale: 'en', catalog: englishMessages })
      })
    return () => {
      current = false
    }
  }, [locale])

  useEffect(() => {
    document.documentElement.lang = locale
    if (catalogState.locale === locale) updateMetadata(page, t)
  }, [catalogState.locale, locale, page, t])

  const value = useMemo(() => ({ locale, setLocale, supportedLocales, t }), [locale, setLocale, t])

  return (
    <I18nContext.Provider value={value}>
      {catalogState.locale === locale
        ? children
        : <div className="language-loader" role="status" aria-label="REMIS">REMIS</div>}
    </I18nContext.Provider>
  )
}
