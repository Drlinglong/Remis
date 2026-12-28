---
name: remis-agent
description: Operate Remis through its localhost Agent API to inspect or import supported game mods, plan and monitor localization, validate or repair results, and prepare outputs safely, including Probably Stolen native CSV and managed-text companions. Use when a user asks Codex to control Remis, localize a mod, inspect failed entries, or prepare an installable localization package.
---

# Remis Agent Operator

For a read-only second opinion on existing translations, see
[Translation Review](../remis-translation-review/SKILL.md). This works with local
file pairs or managed proofreading reads and needs no experimental model review.

For a recorded review, the [pre-save context check](../remis-translation-review/SKILL.md#review-the-proposed-result-before-handoff)
lets an external reviewer inspect the combined edits and their neighbors before
the player saves. A confirmed preview alone leaves translations untouched.

Advanced workflows have focused operator Skills, all backed by Remis APIs:

- [Native Batch](../remis-native-batch/SKILL.md): submit and retrieve jobs across shutdown/restart.
- [Chinese conversion](../remis-chinese-conversion/SKILL.md): deterministic simplified/traditional or regional vocabulary conversion with retained artifacts.
- [《火星求生》游戏语言包](../../../docs/zh/developer/mars-base-patch-agent-api.md): Agent-only packaging of historical translations, converted official Chinese and verified model results into an independent Mod. Check availability first. Packaging does not authorize paid work, installation, or publication.

Load the relevant Skill only when the user requests that advanced workflow.
Native Batch, Chinese conversion and Surviving Mars game language packs are
available by default through the Agent API. Model review, terminology coverage and legacy
immediate translation endpoints require developer opt-in. Use the ordinary
translation workflow for player requests and leave developer flags alone.
Check live capabilities before loading or invoking any experimental workflow.
See [experimental API policy](../../../docs/zh/developer/advanced-agent-policy.md)
only when the user explicitly requests developer experimentation.

术语开发分支补充：维护词条应复用现有词典编辑库，优先使用
`/api/agent/glossaries/terminology`、原词典编辑界面及
`/api/agent/term-releases/from-glossary` 冻结版本。具体字段、人工审阅、
指纹校验和普通翻译器的语境匹配边界见
[词典接入契约](../../../docs/zh/developer/terminology-glossary-integration.md)。

For source-only edits, documentation and static checks, inspect the relevant
code, routes or tools without starting Remis or calling live endpoints.

For live operations, verify the intended release or development baseline before
launch and check capabilities once the service is running. A matching VERSION string alone does not establish workflow
availability. Preserve existing worktrees and their runtime data.


Treat Remis as the execution plane. Use Codex to understand intent, inspect the
workspace, explain progress, and apply the user's authorization. Use Remis APIs
for bulk translation and managed workflow state changes. Reading source files,
translations and Mod metadata directly is allowed for inspection, comparison,
quality discussion and sampling; never read provider credential files.

For explicitly approved corrections to a few identified entries, prefer the
Remis proofreading save workflow so the translation archive stays synchronized.
Direct targeted edits are also allowed when authorized: preserve keys, semantic
tokens, encoding and layout, verify the exact diff, and reconcile the reusable
baseline. If synchronization is unavailable, report that the file is corrected
but the baseline is not yet synchronized. Never expand this permission into
bulk file translation or direct database writes.

Do not generate an entire Mod translation in the conversation and import it
through proofreading save as a substitute for a Remis model job. Proofreading
is for identified corrections to existing translations, not an alternate bulk
translation entry point. Native OpenAI Batch may use the advanced Agent workflow. Immediate trials require
explicit developer opt-in; check live capabilities before using the workflow in
[the native trial guide](../../../docs/zh/developer/native-openai-localization-trials.md);
retain model requests, raw responses, usage and validation in managed state.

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

## Explain things to players first

Default to plain language for players and other nontechnical users, including
when reading technical API references or developer contracts. Lead with what
the user may experience, why it matters, and the next action. Do not paste raw
API fields or terms such as archive identity, baseline, or custom into the
initial explanation. Expand into implementation details when the user asks,
or when their question explicitly concerns development. Keep approval scope,
costs, data-loss risks and uncertainty clear in either style.

Run requested read-only inspection, validation and previews without interrupting
the player. For a decision involving fees, external transfer, export, deployment,
replacement or publication, state the concrete effect. Name the recipient and
content for external transfer, the destination and affected files for a write,
and the Steam account, item and visibility for an upload. Mention possible
provider charges and respect any limit the player supplied. Use one confirmation
to cover related effects when all of them are visible. A clear instruction for
the same scope already supplies authorization. Use the API's authorization
fields to record it; ask only about missing decisions or a material scope change.

For shell translation, say: "We strongly recommend a separate project for this
language. Switching shell languages in one project can mix up saved translations,
so later Mod updates may reuse the wrong text and need extra corrections. You
can still continue with this project." Do not imply inevitable database damage.
For corrections awaiting baseline synchronization, say that the file is fixed
but the saved translations used by future updates have not yet been updated.

## Establish the local boundary

1. Work only with the official repository or an installed Remis application.
   For a development checkout, record `git rev-parse HEAD` and
   `git describe --tags --always --dirty` before launch. Compare the actual
   commit with the task's intended code baseline (the official release target
   when operating a release checkout). A matching `VERSION` string is not a
   code-version check. Resolve a wrong checkout before proceeding; do not reset
   or replace another task's work. Historical notes and memories describe their
   original code baseline, not the capabilities of newer releases.
2. Start the installed application, or run
   `scripts\developer_tools\windows\run-dev.bat` from the root of a development
   checkout. Respect the Python/Conda environment chosen by that launcher.
   For API-only work use `run-dev.bat --backend-only`; it reuses a healthy
   matching backend and starts no frontend or visible console. Do not repeatedly
   launch the full desktop environment to recover only the backend.
3. Verify `GET http://127.0.0.1:1453/api/health`.
4. At the start of a live workflow call
   `GET http://127.0.0.1:1453/api/agent/preflight` once for the intended provider.
   Reuse the successful result through planning, import, polling and validation.
   Refresh on a new workflow, service restart or change of endpoint,
   build, configuration, provider, model, project or target. Refresh failed, incomplete or contradicted
   results before relying on them. A failed release lookup alone does not warrant a loop.
   This check cannot grant approval or prove access to the intended model.
   Verify that access separately before paid work. Report whether the installed
   version is behind the latest GitHub Release. If GitHub cannot be reached,
   report that the check failed instead of claiming the version is current.
5. Read `GET http://127.0.0.1:1453/api/agent/capabilities` before choosing a
   game, language, provider, model, or action. Reuse capabilities under the same
   conditions. Always use current job state for allowed actions. Use each game's `game_support`
   projection, then inspect a candidate source or project with the game-support
   endpoint before planning. Support is limited to recognized resource formats
   and does not mean in-game runtime verification.
6. On first setup, inspect `provider_setup` from preflight. If no cloud
   credential is configured, immediately guide the user to Remis Settings >
   API Settings before planning cloud translation. Offer to explain that an API
   key is a secret provider credential tied to authentication and often
   billing. Never ask the user to paste the key into chat.
7. A deliberately selected local provider may be keyless; verify its local
   connection instead of demanding a cloud key.
8. Never read, print, transmit, or ask Remis to return a provider API key.
9. Never expose Remis beyond localhost.

If the service or capability endpoint is unavailable, diagnose that boundary
before touching a mod.

## Probably Stolen / 深空当铺

Read [the game operator reference](references/probably-stolen.md) before this game's
workflow. It routes native CSV, managed JSON/IL, fixed-language lookup methods,
author-specific English catalogs, incremental recovery, multilingual export and local updates.
Use `game_id: "probably_stolen"` with the actual source language and prefer an independent
companion enabled alongside the original. Discover project file IDs through the Agent API.
An import copy is preparation storage; preserve the original DLLs and Workshop cache.
Extra CSVs cannot fix a method hardcoding Chinese, and replacing an English catalog does
not enable a language gate that accepts only English. Review those execution paths before
choosing a bridge or retranslating existing output. Unsupported serializers, cached objects
and unreviewed IL stay visible as coverage gaps. Preserve approval for paid work/export/install,
and record runtime acceptance per source version and tested language; generic support flags
remain conservative. See the reference for the governed plans, guards and evidence links.

## Follow the governed workflow

Use the steps that apply to the request. For an existing job, go directly to
its current state after the runtime checks.

**Route the input before generic folder import.** If the user asks how to
localize Surviving Mars or supplies `ModContent.fpk`, first read
[the Mars player guide](../../../docs/zh/user-guides/surviving-mars.md) and
[the FPK API workflow](references/api-workflow.md#prepare-an-fpk-and-deliver-an-internationalized-mod).
Use the original author's locally downloaded FPK with the preparation API;
do not feed the archive or its containing Workshop folder into generic CSV
import. After preparation returns a persisted `project_id`, continue translation
on that existing project. The built-in Help Copilot can guide the preparation
UI; its ordinary new-project translation planner does not unpack FPKs.

1. Use the release and provider-setup results from the runtime checks above.
2. Inspect the mod folder with `POST /api/agent/projects/inspect`, including
   `game_id`, `source_language`, and `game_version` when known. Read the returned
   `inspection.game_support` diagnostics and recognized-resource coverage. A scan-time
   `game_version` on inspect is a one-time discovery hint. To bind a known
   version to the approved project, include it in `POST /api/agent/projects/plan`;
   Remis persists it and uses it for discovery and translation.
3. If needed, create an import plan with `POST /api/agent/projects/plan`.
4. Show the plan, source path, detected game evidence, and copy/reference mode.
5. Obtain explicit user approval, then call `POST /api/agent/projects`.
6. Create a translation plan with `POST /api/agent/jobs/plan`.
   Choose `workflow: "initial"` or `workflow: "incremental"`; omitted means
   `initial`. Incremental work compares recognized entries, not mod version
   alone. For a no-cost Agent preview, call
   `POST /api/agent/projects/{project_id}/incremental-preview` first; it
   requires no provider and writes no project, archive, or output data. Bind
   the reviewed preview with its `fingerprint` in
   `expected_preview_fingerprint` when planning. Incremental `dry_run: true`
   now executes the entry diff without a provider; initial-translation dry-run
   remains a readiness check. Incremental checkpoint resume is unsupported; make a fresh plan for
   incremental work. Custom shell languages are limited to Paradox initial translation.
7. Select one explicit `translation_context_mode`: `none`, `glossaries`, or
   `archive`. Never reconstruct this choice from legacy booleans.
8. Read and show `context_readiness`, including the source-snapshot match,
   published release, project glossary entry count, and pending candidate count.
   Do not describe `archive` as active or complete unless `can_start` is true.
9. Show target languages, provider/model, estimated risk, and whether model
   calls can incur cost.
10. For a zero-cost readiness check, set `dry_run: true`. Otherwise obtain
   explicit approval before `POST /api/agent/jobs`.
11. Poll `GET /api/agent/jobs/{job_id}` until a terminal or actionable state.
12. Inspect `GET /api/agent/jobs/{job_id}/validation`.
13. Retry deterministic failures first. Request approval before model-backed
    repair with `POST /api/agent/jobs/{job_id}/repair`.
14. Preview export with `GET /api/agent/jobs/{job_id}/export-preview`.
15. Follow that game's preview contract. For a deployment-enabled game, show
    overwrite and deployment risks, then obtain explicit approval before
    `POST /api/agent/jobs/{job_id}/approve-export`. For manual-install outputs,
    show the package and manual installation boundary; do not call
    `approve-export`.

For Project Zomboid and RimWorld, source resources remain read-only and outputs
are separate manual-install packages, one package per target language. Their
export preview lists existing valid local packages and uses
`export_mode: "manual_install"`; `approve-export` does not install or deploy
them. Surviving Mars preview lists existing CSV files that pass the table
header and parser checks. Consult the dynamic
`game_support` contract for recognized formats and limitations; keep unknown
fields, conditions, inherited values and runtime-generated text visible for
human review.

For Surviving Mars, use `game_support.csv_contract` and the dynamic scan to
confirm recognized CSV resources, entry counts, diagnostics, and runtime status.
Only `ModItemLocTable` CSV with the declared five-column header is supported;
IDs stay exact strings and only `Translation` is writable. Initial translation,
and incremental update keep using the existing CSV project workflow. Automatic
format validation exists, while the dedicated player-facing proofreading UI is
not yet complete. Do not require that UI to finish a Mars workflow. The targeted
Agent proofreading API below is a separate capability. A separate approved local-package workflow can wrap an existing
project translation output as a translation-only Mod; it does not translate
additional files or copy source assets. For an FPK archive, select Surviving
Mars in Create Project; a separate preparation window explains the choices
before inspecting the archive. Use `game_support.source_pipeline` and its
approval-gated plan/prepare endpoints. The default `delivery_mode` is
`source_copy`; `text_only` creates CSVs without Lua rewrites and keeps the
original Mod as a required dependency. Candidates still needing review stay
out of the translation CSV and are not rewritten. Prefer the complete source
copy when hard-coded text must be covered. Preserve `run_id` for future
updates and stable ID matching. The normal delivery UI offers a full source
copy or translation-only package; runtime overlays are advanced API
configuration and require a verified binding profile without blockers. A
source copy receives a new Mod ID and a `[Remis i18n]` title prefix; it
replaces the original, so never enable both. These operations do not overwrite
Workshop caches, install files, publish, or prove runtime/save compatibility.
Per-language folders such as `fr-prepared` and `de-prepared` are durable project
translation outputs, not installable Mods or disposable scratch files. For a
multilingual FPK project, select all intended language outputs in a single
pipeline export plan. The resulting one `package_path` contains the language
tables together. Install that complete package, never the individual working
CSV folders. On Windows Relaunched, the local destination is
`%APPDATA%/Surviving Mars Relaunched/Mods/<output_mod_id>/` with `metadata.lua`
directly inside. Text-only packages require the original enabled alongside;
complete source copies replace it and require the original/older patches disabled.
Manual Steam upload/updates require the game's own Mod Editor; Remis does not
pack or upload automatically. Bind the ID returned by the first successful
publication before exporting later updates.
Before exporting a full source copy, inspect its project-scoped Workshop binding
at `GET /api/agent/projects/{project_id}/mars-pipeline/publication`. After the
user identifies their own published copy, save its ID with approved PUT and the
GET revision. Never bind the original author's ID. The saved binding persists
across export folders and appears in project management; export previews include
its snapshot. Changed or corrupt bindings block export instead of reverting to
a new item. Existing exported folders remain unchanged. This local binding does
not verify Steam ownership or upload files; see the API workflow reference.
The built-in Remis chat can guide initial translation and explain this export,
but does not execute incremental updates or package export. Use the project UI
or this Agent API for incremental work; use the package options/plan/export API
below or the corresponding project UI for package generation.

Translation collections combine selected output folders from multiple projects
for the same game. Before operating one, read the user guide at
`docs/zh/user-guides/translation-collections.md` and the exact routes in
`references/api-workflow.md`. Collections preserve independent project and Mod
identities. Surviving Mars exports one multilingual optional Mod that applies a
member's selected translations only while that member Mod is enabled (and the
game language matches); the original Mod must remain enabled. Mars requires
complete, approved text-only coverage and blocks hard-coded/source-copy gaps.
Other games receive separate member directories, not one merged Mod; portable
coverage is unverified and shown as a warning. For Paradox games, preview
cross-member global localization key conflicts and their member pairs; separate
directories do not make conflicting keys safe to enable together, so select a
compatible member set. Never translate, install, or publish automatically. Only
Surviving Mars uses its game's Mod Editor for manual publication; Paradox uploads
follow each game's own workflow.

Inspect `hardcoded_lua` alongside CSV coverage. Its direct Untranslated calls
are candidates, not proof of untranslated natural language. Preserve pure
`<countdown>` variables and `<newline><left>` layout controls verbatim; these
do not need translated IDs. Resource/function tags still carry semantics, and
tagged text containing natural language remains translatable. For dynamic
`Untranslated(lugar)` fallbacks, trace possible values and their existing
`T(id, text)`/CSV mapping before claiming a coverage gap or requiring a full
copy. Do not execute the Mod's Lua to do this investigation.

For FPK preparation, explicitly select `source_language` and inspect source
samples. A CSV filename is not evidence of the language in its `Text` column.
Use `source_table` plus `source_column: "Translation"` when an existing English
translation is the requested source; missing values block preparation instead
of mixing languages. Read the exact request/receipt contract in the API reference.

Direct Untranslated calls that remain after this classification
are review candidates outside the translation job, not automatically included
entries. Report literal/dynamic counts, partial scans and remaining blind spots;
never claim whole-Mod completion from CSV success. Candidate keys are provisional,
not persisted numeric localization IDs. The separate FPK preparation workflow
provides reviewed, hash-guarded rewrites and delivery; it is documented in
[the workflow specification](../../../docs/zh/developer/mars-lua-localization-workflow.md).

For a separate package, use the current preflight result, then request
`GET /api/agent/projects/{project_id}/translation-package/options`; choose an
existing translation output and exact target language from those options.
Create a preview with
`POST /api/agent/projects/{project_id}/translation-package/plan`, show its
package identity, selected output, game-language token, output files, and risk
fields, and obtain explicit approval before
`POST /api/agent/projects/{project_id}/translation-package` with
`approved: true`. This is a local write only: it makes no paid provider call,
does not overwrite an existing package, and writes outside the game directory.
The package has a required dependency on the original Mod, contains only
translation CSV content and Mod metadata, and is not runtime-verified. Do not
call the standard `approve-export` deployment endpoint for this package.

For Agent-driven proofreading, use `GET /api/agent/proofread/{project_id}/{file_id}`
and `POST /api/agent/proofread/save`. Preserve `document_revision`, obtain
explicit approval for the exact edits, and send `approved: true` plus the
non-empty revision as `base_revision`; on a revision conflict, reload and
re-review before saving. This route delegates to Remis's proofreading service
and archive synchronization, and accepts only project-indexed translation
files (never source files or files from another project).

Published Mod Archives can be removed through the approval-gated Agent endpoint
documented in the API reference. Archive removal deletes only regenerable
context releases, drafts, evidence aggregates, and analysis checkpoints. It
must preserve the project, source files, project glossary, and neologism
candidates.

Read [references/api-workflow.md](references/api-workflow.md) for payloads,
response fields, status handling, and error semantics.

## Respect approval gates

The following actions need explicit user authorization:

- starting a job that can spend model credits;
- running model-backed repair;
- exporting or deploying files;
- overwriting an existing localization folder.
- removing a published Mod Archive and its resumable analysis checkpoints.

Show the concrete plan or preview before execution. Existing explicit approval
in the conversation remains valid within its scope; do not repeatedly ask for
the same action. Ask only when authorization is missing or an action changes
the approved provider, model, language, destination or overwrite scope.

## Shell languages and Steam Workshop assets

For an unsupported game language, use `custom_lang_config` in the Agent plan.
Keep the actual translation language distinct from the game's loading language:
Italian content may use `l_english` as its shell. Read `shell_languages` from
capabilities and the returned plan's `translation` details; preserve this
configuration when retrying or resuming. A shell does not make Italian an
officially supported game language.

Strongly recommend a separate project for each actual shell language. Custom
languages share the `custom` archive identity within a project; changing the
free-text language name does not isolate a baseline. This is advice, not a
project-creation requirement or a ban on mixing languages. Officially supported
languages can coexist in one project. When the user chooses a separate project,
import a fresh source copy through Remis and do not inherit translation-directory
associations from the multilingual project.

Use `/api/agent/steam-workshop` for local publishing assets. The Workshop item ID
is explicit input, not mandatory project metadata. It may be read from source
metadata when available; otherwise ask the user. Fetch the source description,
generate the approved localized candidate, and save/select description and cover
versions through Remis. These operations save local candidates, not publish to
Steam. See the API reference for endpoints and payloads.

For Surviving Mars Mod uploads, keep Remis API preflight separate from the
official Mod Editor's publish validation. Read the [Mod Editor upload
preflight guide](../../../docs/zh/user-guides/surviving-mars-mod-editor-upload-preflight.md).
When Chinese appears garbled in Mod Editor, identify the selected copy by its
ASCII Mod ID and output path, not by its displayed title. The exact `Last
Changes` error means that field is missing on the selected Mod; a successful
Remis preflight does not mean the Mod can upload or that an upload succeeded.

## Report progress without guessing

### Experimental Batch and terminology API

Check capabilities for `batch_jobs` before using it. This feature is developed
for advanced Agent users in v3.3.0, with no GUI entry. Other unfinished workflows remain disabled unless their explicit experimental opt-in is enabled.
Read [the Batch handoff](../../../docs/zh/developer/openrouter-batch-agent-api-handoff.md)
for the implemented endpoints, authorization, artifact contract, and limitations.
Publish immutable `/api/agent/term-releases`, then plan `/api/agent/batch-jobs`;
choose context mode explicitly and acknowledge provisional terminology.
Keep content locale separate from the engine language slot. A paid submission
needs existing scope authorization and a stable idempotency key. Never blindly
retry a `submission_unknown` job. Refresh and collect explicitly after restart;
review diagnostics, plan apply, and apply only with authorization. Apply creates
new managed translated resources; it is not an installable Mod export or upload.
No real-provider Batch acceptance is claimed by simulated tests.

Use the API response as the source of truth. Report:

- project and job identifiers;
- normalized status and stage;
- completed and total files;
- validation errors, warnings, and human-review items;
- `allowed_actions`;
- output paths only after Remis reports them.

Do not claim that a task completed because a request was accepted. Do not
invent percentages, translated entry counts, validation results, or exports.

## Handle failure safely

- On `409 approval_required`, show the plan and reconcile the required scope with existing explicit authorization. Ask only for missing approval. Never bypass the API gate.
- Treat `409 project_context_not_ready` as a hard context-preparation boundary.
  Report the returned `context_readiness` details; do not silently downgrade to
  glossaries or no context.
- Treat `409 overwrite_confirmation_required` as a separate overwrite gate.
- Treat `404` as stale or unknown state; re-list projects or inspect registry
  recovery information before retrying.
- Keep ambiguous translations for human review.
- Never bypass path validation or deploy directly into a game directory.
  Follow the targeted-correction boundary above for approved small edits.
- If pause or cancel is not listed by the capabilities endpoint, say it is not
  safely supported in this build.

## Finish with an audit-ready summary

State what Remis actually did, what validation found, what remains for human
review, and whether any approval is still required. Keep provider secrets and
unrelated local paths out of the summary.
