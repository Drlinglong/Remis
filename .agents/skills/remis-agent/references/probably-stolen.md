# Probably Stolen: operator workflow

Use this reference for native CSV, managed DLL text, third-party translation catalogs,
incremental updates, and independent local companion delivery. It supplements
[api-workflow.md](api-workflow.md). The
[loading and patch-selection guide](../../../../docs/zh/developer/probably-stolen-runtime-and-patch-selection.md)
explains why a particular adapter is needed; the
[acceptance record](../../../../docs/zh/developer/probably-stolen-validation-20261031.md)
limits the in-game claims. Read the decision table before choosing a bridge.

## Discover before mutation

Run `GET /api/health`, `/api/agent/preflight`, and `/api/agent/capabilities` against
the intended localhost checkout. A development feature may be absent from an installed
release with the same version label. Follow returned `game_support`, `allowed_actions`,
and persisted state; do not synthesize missing capabilities or use GUI-only paths.

List projects with `GET /api/agent/projects`. Read registered `file_id`, `file_path`,
`file_type`, and `status` using `GET /api/agent/projects/{project_id}/files`.
Never copy IDs from an example or calculate UUIDs as a replacement for discovery.
Inspect one manifest root with `/api/agent/projects/inspect` and explicit
`game_id: "probably_stolen"`, `source_language`. Chinese uses Remis `zh-CN`, game slot `zh`.

For external Mod folders, use `import_mode: "copy"` so project metadata stays in Remis.
Reference mode is reserved for sources already inside Remis storage. Resolve blocking
diagnostics before requesting a project plan. For DLL-only sources, inspect and prepare
the selected text first, then inspect the prepared source.

Classify actual text consumption:

| Evidence | Route |
|---|---|
| Native CSV plus current-language lookup | Normal import/translation; native independent export |
| CSV lookup hardcodes a source locale | A reviewed, version-pinned dedicated adapter is needed; extra CSVs alone cannot work |
| Embedded JSON or reviewed IL literals | Managed inspection/preparation, then normal translation and managed export |
| Existing English-only catalog | A reviewed author-specific profile; inspect the locale gate, lookup signatures and dictionary load order |
| Cached objects or unsupported native/serializer/generic paths | Explicit reviewed roots or report a coverage/development gap; never silently claim support |

Preserve the original folder/Workshop cache. Localize only reviewed display text;
leave IDs, file paths, logic literals, unresolved candidates and unsupported hooks visible.
Use the user's provider/model/reasoning/concurrency and carry existing approval forward.
Do not hardcode the provider used in a previous demo for a new user.

## Prepare and translate

Native import uses `/projects/plan` then `/projects` with approved `plan_id`.
Managed preparation uses these paths under `/api/agent/probably-stolen`:

1. `POST /managed/inspect`: `{"folder_path":"<original manifest root>"}`.
2. `GET /managed/inspections/{scan_id}?offset=0&limit=500` until `next_offset` is null.
   Views are `entries`, `static_roots`, `resource_readers`; do not select every Chinese IL literal blindly.
3. `POST /managed/prepare/plan`: `scan_id`, descriptive `name`, `source_language`,
   explicit `selected_entry_ids`, optional reviewed `static_roots`.
   Only the reviewed CyberElectronics catalog uses `author_catalog: true`.
4. Review counts, risks, unselected candidates and source hashes, then
   `POST /managed/prepare`: `{"plan_id":"<returned id>","approved":true}` under the user's preparation scope.
5. Use the returned project for ordinary `/api/agent/jobs/plan` and `/jobs`.
   Specify target languages and `translation_context_mode`; inspect `context_readiness` before paid execution.
   Preserve paid-translation approval scope. Poll terminal state, validation and output paths.

Managed source CSV is a transport format, not evidence that the original Mod uses CSV.
The prepared project must contain text and binding metadata, never copied original DLLs.
Game `[...]` display text is translatable; keep placeholders and tags using this adapter's own
syntax contract rather than Paradox masking rules. Use game/Mod dictionaries with explicit locale scope.

## Updates and recovery

Re-scan the current original before export/install. DLL hashes and MVIDs are guards,
not editable version labels. Identical source ID/text sets and catalog profiles may
use `source_binding_project_id` below after new preparation. Changed sets require incremental work.

For the existing translation project, call
`POST /api/agent/projects/{id}/incremental-preview` with
`{"custom_source_path":"<new prepared source>","target_lang_codes":["ja","fr"]}`.
Review `new`, `changed`, `unchanged`, `deleted`, `model_submitted`, and review-required counts.
Plan with `workflow: "incremental"`, that source path, and
`expected_preview_fingerprint: "<returned fingerprint>"`. Keep the original model configuration.
Content-derived keys can make edited text appear as one deletion plus one new entry.

If a known populated legacy archive is missing only its project-ID association, approved
`POST /api/agent/projects/{id}/baseline/associate` with `{"approved":true}` uses an exact
existing identity/name; conflicts and fuzzy matches are blocked. Re-preview afterward.
Do not pay for an all-new result until the apparent lack of baseline is understood.

Incremental task checkpoint resume is unsupported: use a fresh plan. Exact-prompt
accepted/partial request caches can still recover independently validated entries across fresh
managed output directories; this is not checkpoint fabrication. Retain model evidence and retry
only failed entries. If translation was archived before a later source-advancement failure,
re-preview after fixing the cause: the completed content should require zero additional model calls.
Never edit task/database state or copy caches to evade identity checks.

## Export and install

After validation and review, discover eligible files from the project's `/files` endpoint.
The `done` status is necessary for project file selection but does not replace token,
completeness, revision or source-binding checks. Complete proofreading through its existing
approved revision-aware save API only after review; do not stamp incomplete content as done.

`POST /api/agent/probably-stolen/export/plan` accepts:

```json
{
  "job_id": "<completed job in this project>",
  "translation_file_ids": ["<registered ja file>", "<registered fr file>"],
  "target_languages": ["ja", "fr"]
}
```

This combines completed outputs from the same project across jobs. Do not combine this
selector with `output_folder_name` or `target_language`. For identical-source refresh only,
add `source_binding_project_id: "<fresh prepared project>"`. Otherwise leave it out.
For one job's own outputs, use its preview and `target_language` or `target_languages`.
Read `package_files`, languages, original dependency, runtime hash and fingerprint.
Approved `POST /export` uses `plan_id`, `approved: true` and returns a new ZIP, not an installation.

With local install/update authorization, call `POST /install/plan` with:

```json
{
  "export_path": "<returned managed ZIP path>",
  "mods_directory": "<installed game>/Mods",
  "replace_existing": true
}
```

Omit `replace_existing` for a new installation. Updating requires explicit replacement scope,
an owned matching companion and the unchanged planned tree fingerprint. Review the concrete plan,
then `POST /install` with approved `plan_id`. It stages outside Mods, verifies bytes, retains
the previous directory and restores it if the swap fails. Preserve backup paths in the receipt.
Do not manually delete the old directory to bypass this contract or install individual working CSV folders.

Verify installed bytes, unchanged originals and current source hashes. Restart the game;
keep original and companion enabled together. Native/managed bridges declare different capabilities;
follow the manifest and official scanner, never disable security checks. A ZIP passing checks
or a Mod loading successfully is not proof of rendered dialogue/UI. Record the exact user-tested
language, source version and symptom. Updating a local pack is never permission to upload to Steam.

## Diagnose partial success

- Names translated, dialogue Chinese: find the exact source sentence and translated CSV key;
  then inspect the lookup path, author locale gate and cached objects before retranslating.
- Mixed description: check runtime composition of names plus arrival/flavor text and each path's coverage.
- Language switch changes nothing: check restart, lifecycle subscriptions, dictionary reload and load order.
- Source mismatch: re-inspect/prepare; do not replace hashes manually.
- `ShouldTranslate` English-only: replacing catalog resources alone is insufficient. The maintained
  Cyber adapter handles its three bound callers, including inlined-getter risk; other profiles need development review.
- Test doubles must reproduce restrictive locale conditions. Keep native English, missing/empty locale,
  disabled dependencies, third-party Harmony owners, and invalid binding cases in runtime regression tests.

Private `outputs/`, `source_mod/`, `my_translation/` and runtime state remain local.
Maintain portable code/tests and a scoped acceptance record; never publish community DLLs, provider secrets,
or a developer's machine-specific receipts as the reusable integration contract.
