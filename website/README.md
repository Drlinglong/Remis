# Remis product site

React/Vite source for the Remis GitHub Pages site.

The home page imports the app monogram and Victoria 3 demo text directly
from the repository. The cover adapts event 5 and follows the project glossary for
蕾姆丝 → Remis. Its two detailed event examples use the actual Chinese source and
English translation in `assets/release_demo_content`. The game preview substitutes
illustrative names locally and makes no model requests. The Agent introduction
follows the demo, with three copyable requests. The 1,000-entry update is an illustrative
example, not a benchmark. The feature directory at `/Remis/features/` lists
workflow access, limitations and documentation. Keep its fragment links stable.
Check the motion with reduced motion enabled as well as with normal scrolling.

The demo links to the same proofreading screenshots used by the READMEs.
When the UI changes, recapture both `review-zh.png` and `review-en.png` with
the Victorian theme and the four event 2 entries of The Last Roman. Use
isolated data. The release demo has one English translation per entry, so the
illustrative draft and final columns show that same text. Never capture user
data or credentials. The game icons are shared with the [README](../docs/assets/games/SOURCES.md).

When a workflow ships, check its entry point against the release candidate.
Update the feature directory, homepage, the relevant guides and all three repository READMEs.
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
