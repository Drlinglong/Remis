# Remis product site

React/Vite source for the Remis GitHub Pages site.

The homepage uses a fixed multilingual example to show how a game variable
survives translation. It makes no model requests. The workflow directory at
`/Remis/#workflows` links to desktop glossaries, Project Archive and the
external-agent example at `/Remis/codex/#batch`.

The gallery and repository READMEs use the same screenshots in `public/assets/`.
Before release, open the current proofreading, project overview and glossary pages
with isolated demo data. Check the controls against the screenshots. When a view
changes, recapture both `-zh.png` and `-en.png` at 1440 × 900 with the Victorian
theme. The Port Meridian example uses English source text and the key
`city_gates_open`. Never capture real user data or credentials.
The game icons are shared with the [README](../docs/assets/games/SOURCES.md).

When a workflow ships, check its entry point against the release candidate.
Update the workflow cards, the relevant guides and all three repository READMEs.
Keep installer support distinct from development-only adapters. For example,
the 3.6.1 installer includes the Probably Stolen glossary. The new import
workflow requires a build that advertises the adapter in Agent capabilities.

## Local development

```powershell
npm install
npm run dev
```

Vite serves the site under `/Remis/` so local routing matches the GitHub Pages project URL.

## Verification

```powershell
npm run lint
npm run test
npm run build
npm run preview
```

The site is a true multi-page Vite build. Each public route has its own HTML entry:

- `/Remis/`
- `/Remis/codex/`
- `/Remis/codex/`
- `/Remis/engineering/`
- `/Remis/aventine/` (redirects to the standalone Aventine benchmark site)
- `/Remis/guide/`
- `/Remis/roadmap/`

GitHub Actions deploys `website/dist` when site changes land on `main`.

## Internationalization

The product site supports the same 11 languages as the Remis desktop app:

- English
- 简体中文
- Русский
- 日本語
- Deutsch
- Français
- Español
- 한국어
- Polski
- Português (Brasil)
- Türkçe

Language selection follows this order:

1. A valid `?lang=` URL override;
2. The visitor's manual choice stored in `localStorage`;
3. The first supported entry in `navigator.languages`;
4. English fallback.

Visitors can change language from the header on every page. Manual choices persist,
update `<html lang>`, and refresh each page's title, description, and Open Graph copy.
Non-English catalogs are loaded on demand so the default bundle does not contain all
ten additional translations.

`src/i18n/source-messages.json` is the canonical message contract. Every translation
array must have the same number of non-empty entries, which is enforced by unit tests.
Product and technology names such as Remis, RAG, LLM, Ollama, OpenAI, PydanticAI, and
LlamaIndex, and Aventine are also protected from accidental translation.

## Engineering diagrams

The Engineering page republishes the repository's existing animated workflow SVGs:

- `public/assets/project-management-workflow.svg`
- `public/assets/incremental-update-workflow.svg`
- `public/assets/agentic-repair-workflow.svg`

These are copied from the README assets in the repository root so GitHub Pages can
serve them under the `/Remis/` base path. Keep the public copies synchronized when the
source workflows change. The page supplies adjacent text for input, retained state,
model role, and recovery behaviour; reduced-motion visitors receive the text without
the animated image.
