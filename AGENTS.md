# Remis agent instructions

Remis is a complete local localization application. Its Codex Skill is an
operator guide over the product; it is not the product itself.

## Safe operating boundary

- Bind the backend to `127.0.0.1`.
- Never read, print, log, or return provider API keys.
- Use `/api/agent` for Agent-driven operations instead of bypassing Remis with
  direct filesystem edits.
- For live operations, follow the [operator preflight](.agents/skills/remis-agent/SKILL.md#establish-the-local-boundary) once per workflow. Reuse a valid result within that workflow. Source-only edits and local static checks use the relevant repository checks without starting Remis.
- On first setup, prompt for provider configuration in Remis Settings. Offer to
  explain API keys, but never ask the user to paste a secret into chat.
- Require explicit approval before paid translation, model-backed repair,
  export, deployment, or overwrite.
- Preserve Paradox keys, variables, formatting, encoding, and folder structure.
- Permanent design prohibition: never replace semantically meaningful Paradox
  tokens such as `$...$`, `[...]`, or formatting tags with generic placeholders
  (for example `变量1` or opaque sentinels) before sending text to an LLM. The
  complete source context must remain visible. Quotes and escaped line breaks
  are no longer masked either: the legacy `[[_QT_]]`/`[[_NL_]]` input masks
  were retired on 2026-10-09. Source values may only be serialized (for
  example as JSON string literals), never replaced; outputs are normalized
  after the model returns them. Do not reintroduce input masks.
- Leave ambiguous text for human review.

## Probably Stolen localization routing

For 深空当铺 / Probably Stolen, read `.agents/skills/remis-agent/references/probably-stolen.md`.
Use its patch-selection guidance before assuming native CSV covers DLL dialogue or that an
English translation catalog works in other locales. Keep original Mods unchanged and select
the matching native, managed, or reviewed dedicated adapter. The architecture, limitations,
and version/language-scoped acceptance records are linked from that reference; historical
research is not the current support contract. Use Agent APIs for managed state and delivery.

## Standing authorization for Surviving Mars preparation

When the user asks to localize a specified Surviving Mars Mod or create its
translation project, that request authorizes the agent to use the existing
`tools/remis_fpk` tooling, inspect the original FPK read-only, extract it into
new isolated Remis storage, inspect localization and hard-coded candidates, and
prepare/import the project through `/api/agent/mars-pipeline`. Do not ask for a
second authorization merely to use the bundled tool or unpack the archive.
A feasibility-only request authorizes isolated inspection/extraction, but not
creation of a translation project unless requested.

Review the concrete preparation plan, preserve unresolved candidates for review,
then send `approved: true` based on this existing task authorization. That API
flag records authorization; it does not require another chat confirmation.
Use the user's chosen delivery mode; if none is chosen, inspect coverage first
and explain the resulting choice. Keep the source archive and Workshop cache
unchanged. Normal preparation must use Remis APIs; standalone tool inspection
or extraction into a fresh isolated diagnostic directory is also authorized,
but must not bypass managed project state or a rejected validation.

Preparation alone does not authorize charges, deployment, overwrite, or upload.
An explicit request to translate with a named provider/model already authorizes
that translation within the requested scope and any stated budget; carry it
forward instead of asking the same question again. Obtain missing authorization
only for actions genuinely outside that scope.

An archive validation failure is a technical blocker, not missing permission to
use the tool. Inspect and report the failing condition; do not disable bounds,
skip assets silently, or claim unsupported archives are supported. Authorization
to use the existing workflow does not itself authorize changing reader code or
loosening validation. Treat a necessary compatibility fix as a separate code
change, subject to the user's development scope.

## Repository workflow

- Maintain the FLPK reader in [remis-fpk](https://github.com/Drlinglong/remis-fpk).
  Check the latest upstream package before investigating a new archive profile.
  Follow [the sync instructions](tools/remis_fpk/README.md#updating-the-bundled-reader)
  to import reviewed commits. Keep Remis integration tests here.

- Backend: Python FastAPI under `scripts/`.
- Desktop frontend: React/Tauri under `scripts/react-ui/`.
- Product website: React/Vite under `website/`. Before changing GitHub Pages,
  its assets, or release-facing website copy, read [the website design contract](website/DESIGN.md)
  and [verification notes](website/README.md). Preserve the player and portfolio
  goals across languages. Record newly agreed design decisions in the contract.
- Codex operator Skill: `.agents/skills/remis-agent/`.
- Create every local Git worktree under
  `J:\V3_Mod_Localization_Factory-worktrees\<worktree-name>`.
- Never create a Remis worktree under
  `C:\Users\Drlin\.codex\worktrees`, elsewhere on the C drive, or under the
  repository's `.tmp` directory unless the user explicitly overrides this
  rule. Resolve and verify the absolute target path before running
  `git worktree add`.
- Write Git commit messages in English using
  `<type>(<scope>): <subject>`.

## Public documentation during releases

When preparing any Remis release, use the previous published GitHub Release
for the same channel as the comparison point when available. Proactively review
and update the [English README](README.md), [Chinese README](docs/README_ZH.md),
[Russian README](docs/README_RU.md), and the relevant GitHub Pages routes in
the same release work. Follow the [public documentation check](docs/en/developer/build-release-script-guide.md#public-documentation-check)
and record what was verified, what changed, and why any of those surfaces
needed no update in the release PR or handoff.

## Frontend maintainability

- Treat any production React component or hook above 500 lines as requiring a
  responsibility review before adding behavior.
- New production JavaScript and JSX files have a hard 600-line limit enforced
  by ESLint. Existing files above that limit have frozen per-file ceilings in
  `scripts/react-ui/eslint.config.js`; never raise those ceilings.
- A component or hook that acquires a third independent responsibility must be
  split into focused components, hooks, or controllers instead of gaining more
  state and JSX.
- Do not add a new responsibility to a legacy file already above 600 lines.
  Refactor it in the same change, or report the architectural blocker before
  claiming the feature complete. A narrowly scoped fix may remain in place only
  when it does not increase the file's frozen ceiling.
- Treat ESLint warnings for function length, cyclomatic complexity, and
  statement count as review findings. Resolve new warnings or document why the
  affected logic cannot yet be safely extracted.
- Frontend completion reports must include relevant file-size changes, added
  state/effects, whether API or workflow state is separated from presentation,
  and the focused tests covering extracted hooks or controllers.
- Passing tests, lint, and build checks does not by itself establish
  maintainability. Review component boundaries before declaring completion.

## Backend maintainability

- New Python production modules have an 800-line hard limit, functions and
  methods have a 120-line hard limit, and McCabe complexity has a hard limit of
  20. CI enforces these limits through
  `scripts/developer_tools/check_python_architecture.py`.
- Existing Python hotspots are frozen at their current values in
  `scripts/developer_tools/python_architecture_baseline.json`. Never raise a
  ceiling to accommodate growth.
- The Python architecture baseline is a ratchet. When a refactor reduces an
  existing exception, lower or remove that exception in the same change so the
  code cannot grow back to its previous size.
- Treat a production module above 500 lines or a function above 80 lines as
  requiring a responsibility review before adding behavior, even when it is
  still below the hard limit.
- Do not add orchestration, persistence, transport, and presentation concerns
  to the same module merely because focused tests pass. Extract stable service,
  repository, policy, or workflow boundaries before declaring completion.
- `scripts/developer_tools` is excluded from the production architecture scan.
  Tests, migrations, and operational scripts remain subject to human review
  even when a numerical exception is recorded.

## Text integrity

- Scripts that read or write source, locale, or configuration files must set
  UTF-8 explicitly. Do not round-trip non-ASCII text through terminal output.
- Before committing locale changes, parse the edited JSON, scan for runs of
  replacement question marks or mojibake, and run
  `scripts/react-ui/src/__tests__/textEncodingIntegrity.test.js`.

Run focused verification for the area changed:

```powershell
python -m pytest -q tests/test_agent_api.py
python -m compileall -q scripts tests

Set-Location website
npm test
npm run lint
npm run build
```

For a development checkout, run
`scripts\developer_tools\windows\run-dev.bat` from the repository root; do not
guess a different Python environment or backend port. The default local service is
`http://127.0.0.1:1453`, unless `REMIS_BACKEND_PORT` overrides it.

Do not claim a workflow completed from request acceptance alone. Use persisted
job state, validation results, output paths, and `allowed_actions` returned by
Remis.
