# Release Build Guide (Tauri EXE and legacy portable ZIP)

## Overview

The formal release path for the 3.3.0 Windows application is the Tauri NSIS
installer built by `scripts/build_pipeline.py`. The older
`archive/build_release_scripts/build_release.bat` remains only for the
historical portable ZIP format and must not be used to produce the current EXE
release.

## Features

*   **Automated Build**: The current pipeline freezes the backend, builds the React frontend, and creates the Tauri Windows installer.
*   **Channel Isolation**: Stable and Agent Preview builds use separate application identities, ports, and data directories.
*   **Dependency Management**: CI installs the locked frontend and website dependency trees before running audits, tests, lint, and production builds.
*   **Structured Output**: Produces a versioned Windows NSIS installer in the release archive.
*   **Legacy Portable ZIP**: The archived batch script can still create the older ZIP format when that format is specifically required.

## Reconcile local work before cutting a release

Record the candidate commit and channel in the private release notes. Run
`git worktree list --porcelain` and `git branch -avv`. For each checkout,
including detached heads and branches already merged, run
`git -C "<path>" status --short --untracked-files=normal`. Check staged,
unstaged and relevant new files separately. Report inaccessible paths as
unverified. Keep local paths, diagnostic files and user content private.

Track each candidate change separately, even within one checkout.

| Source commit or local change | Decision | Evidence at candidate HEAD | Verification |
| --- | --- | --- | --- |
| Feature or fix and its tests | Included, equivalent, deferred or excluded | Destination commit, equivalent diff or reason | Focused test or remaining risk |

A branch can contain both an older squash and a pending fix. Check
`git log --oneline <candidate>..<source>` and compare the affected paths and
tests. For a squash, compare the source tree with the suspected squash commit
and check for later changes. Preserve unresolved work in its original checkout.
Do not stage unrelated files or treat an empty commit range as evidence that
the checkout has no pending changes.

Repeat the inventory before packaging. Reconcile any changes since the first
pass, record the exact build revision, and run the combined tests from that
revision. Include an upgrade from an existing project, a failed provider
request, and a failed archive write when the translation workflow changed.
Keep simulated provider results separate from live model results.

## Required Surviving Mars glossary attachment

Every release must publish the installer together with
`Remis-SurvivingMars-Glossary_<version>.zip` and its `.zip.sha256` file.
The build pipeline validates the reviewed static inputs under
`assets/release_glossaries/surviving_mars/` and generates the attachment beside
the installer in `archive/release/<channel>/`. It never reads live user
databases or calls models. GitHub upload is still an explicit publishing step;
generating the bundle does not publish it.

The bundle contains English/Simplified, English/Simplified-reference/
Traditional Chinese and seven official-wording extractions (pt-BR, fr, de, pl,
ru, es, tr; not human-reviewed) as JSON snapshots, UTF-8 BOM CSV companions, attribution,
review states, context restrictions, aliases and a version/hash manifest.
The glossary resource version is independent of the application version;
unchanged terms are republished as the same resource snapshot.
Link the attachment in release notes and report its resource version and counts.

For attachment-only preparation, run:

```powershell
python scripts/build_glossary_resources.py --version <release-version> --output-dir <release-directory>
python -m pytest -q tests/test_release_glossaries.py tests/test_build_pipeline.py
```

To update the reviewed inputs, use Agent preflight and terminology preview, then
`GET /api/agent/glossaries/{id}/terminology/distribution?locale=...&expected_fingerprint=...`.
This read-only endpoint returns a consistent snapshot of the existing glossary,
preserves effective review states, excludes pending terms and removes local
evidence paths. Review the export, increment `resource_version` and refresh
the static manifest hashes. Do not copy AppData databases or whole job folders.

The resource attachment can ship independently of experimental Batch features.
Its `import_payload` uses the advanced terminology import contract with
`approved: false`; only builds exposing that API can import it that way.
Do not promise an existing GUI file import route in older releases.

## Release Notes Standard

Every release note must be written for ordinary users first and technical readers second.

1. Begin both the English and Chinese sections with `Highlights` / `主要更新`.
2. Reserve that section for important user-visible changes: a significant new
   capability, a major workflow or UI/UX/HCI change, a major change in how Remis
   is used, or a change that may affect an existing project or require action.
3. Write Highlights so a non-developer can understand them without knowing
   implementation terms. Describe outcomes—for example, that Workshop preview
   accurately reproduces links, lists, and separators—not parser internals.
4. Keep refactors, filenames, functions, issues, architecture, test commands,
   security implementation, and similarly technical material under
   `Engineering quality and reliability` / `工程质量与可靠性` below Highlights.
5. Add compatibility, known boundaries, validation, and installer sections as
   needed. Keep English and Chinese equivalent in meaning while writing each
   naturally.
6. Update `releaseDate` in `scripts/react-ui/package.json`, use the same date in
   the current unreleased record at `docs/zh/developer/release-vX.Y.Z.md`, and
   confirm Settings > Version Info > Last Updated displays it. After release,
   an archived copy records the same date in its `Released on YYYY-MM-DD.` line.
   The release metadata test is a mandatory pre-package gate.

Recommended structure:

```markdown
## English

## Highlights

- **New or improved:** ...
- **Removed or changed:** ...

## Engineering quality and reliability

...

## 中文

## 主要更新

- **新增或改进：**……
- **移除或变更：**……

## 工程质量与可靠性

……
```

Before packaging, run:

```powershell
python -m pytest -q tests/test_release_metadata.py
```

The current unreleased record belongs under `docs/zh/developer/`; only
published or historical copies belong under `archive/release_notes/`. The
archive directory's structure, Highlights, and promotion rules are maintained
in `archive/release_notes/README.md`.

## Public documentation check

1. For every release, compare the candidate with the tag of the previous
   published [GitHub Release](https://github.com/Drlinglong/Remis/releases) for
   the same channel. Review the changes and Highlights for features, workflow
   changes, removals, compatibility changes, and game or glossary coverage.
   Confirm the actual entry points and supported scope in the candidate. Check
   whether each capability ships in the installer, requires an Agent, belongs
   to Preview, or is available only in development. For a channel's first
   release, review the candidate directly and record that it is the first.
2. Check and update the [English README](../../../README.md),
   [Chinese README](../../README_ZH.md), [Russian README](../../README_RU.md),
   and relevant GitHub Pages routes as part of release preparation. Review the
   homepage, feature directory, guides, and roadmap where affected. Read the
   [website design contract](../../../website/DESIGN.md) and the
   [site verification notes](../../../website/README.md) before editing Pages.
   Keep the supported scope consistent across the three READMEs and cover
   affected copy across all site languages.
3. Check affected links, download and workflow entry points, images, and version
   claims against the candidate. For Pages changes, run `npm test`,
   `npm run lint`, and `npm run build` from `website/` and preview the affected
   routes as described in the site verification notes. The
   [Pages workflow](../../../.github/workflows/pages.yml) deploys after changes
   to `website/` or the workflow itself land on `main`, and also supports manual
   dispatch. After deployment, check the affected routes and updated language
   versions on the [live site](https://drlinglong.github.io/Remis/).
4. In the release PR or handoff, record the previous published tag, candidate
   revision, documentation updates, and verification results. For each README
   or Pages surface that needs no change, briefly explain why. Record any live
   checks that are still pending deployment.

## Usage

## Tauri installer data policy for the 3.3.0 desktop release

The current Tauri installer is built by `scripts/build_pipeline.py`. First-run
database setup has three layers:

1. The user's AppData database stores local projects, tasks, Model Arena
   history, and user glossaries. Release builds are forbidden from reading it.
2. `assets/skeleton.sqlite` is the checked-in, reviewable release input. The
   build exports only the default glossary data plus the three approved demo
   projects, their file index, and their glossary bindings.
3. On first launch, `scripts/core/db_initializer.py` creates the current schema
   and imports the generated `seed_data_main.sql` and
   `seed_data_projects.sql`.

The only demo projects allowed in an installer are:

- `Project Remis - Demo Mod -EU5`
- `Project Remis - Demo Mod - Stellaris`
- `蕾姆丝计划 - 演示Mod - 维多利亚3`

The build also checks `assets/mods_cache_skeleton.sqlite` and requires it to
contain exactly the same three demos. Extra or missing projects fail the build.
Activity logs, project history, watch snapshots, background tasks, and Model
Arena history are never exported into first-run seed SQL.

To add a future demo, update the `DEMO_PROJECTS` allowlist in
`scripts/utils/export_seed_data.py`, then explicitly run:

```powershell
python scripts\db\generate_skeleton.py --from-development
```

That command overwrites checked-in release assets and therefore requires a
database diff and test review before commit. Normal release builds never run it.

### Building the current stable EXE

Run these commands from the repository root after the release candidate has
passed review:

```powershell
python -m pytest -q tests/test_release_metadata.py
python scripts/build_pipeline.py --channel stable
```

The pipeline uses the `local_factory` Conda environment, freezes and health-
checks the Python sidecar, builds the frontend, and then runs the Tauri build.
The stable NSIS installer is copied to
`archive/release/stable/remis-mod-factory_3.2.1_x64-setup.exe`. Use
`--channel agent-preview` only when intentionally producing the isolated
`3.2.0-agent-preview.1` preview installer.

### Legacy portable ZIP (`build_release.bat`)

The following prerequisites and steps apply only to the historical portable
ZIP script. They are not part of the current Tauri EXE release process.

#### Prerequisites

1.  **Conda Environment**: The script assumes it is run within an activated Conda/Python environment. Please ensure Conda is installed on your system and that the `CONDA_ROOT` and `ENV_NAME` variables are correctly configured in the script.
2.  **7-Zip (Optional)**: If you want the script to automatically generate a ZIP archive, please ensure 7-Zip is installed on your system and its executable (`7z.exe`) is in the system PATH or a default path the script can find.
3.  **Python Embeddable Package**: Ensure that the `python-3.10.11-embed-amd64.zip` file exists in the `archive/build_release_scripts/` directory.

#### Running the Legacy Script

1.  **Activate Conda Environment**:
    Open a command-line tool (e.g., Anaconda Prompt) and activate the Conda environment you are using for building:
    ```bash
    conda activate your_env_name
    ```
    (Please replace `your_env_name` with the environment name defined in the script's `ENV_NAME` variable)

2.  **Execute the Legacy Script**:
    Navigate to the `archive/build_release_scripts/` directory, then run `build_release.bat` only when a portable ZIP is explicitly required:
    ```bash
    cd J:\V3_Mod_Localization_Factory\archive\build_release_scripts\
    build_release.bat
    ```

3.  **Wait for Completion**:
    The script will automatically execute all build steps. Detailed log information will be output during the process. Please wait patiently until the script displays `[SUCCESS] Build process completed!`.

#### Legacy Script Configuration

You can modify the following variables at the beginning of the `build_release.bat` script:

*   `CONDA_ROOT`: Your Conda installation root directory.
*   `ENV_NAME`: The name of the Conda environment used for building.
*   `PROJECT_NAME`: Project name (defaults to `Project_Remis`).
*   `VERSION`: Release version number (defaults to `1.1.0`).

#### Legacy Portable ZIP Process

1.  **Initialization**: Determine the project root directory, release directory name, and path.
2.  **Cleanup**: Delete the previously generated release directory (if it exists).
3.  **Scaffolding**: Create the new release directory structure (`app`, `packages`, `python-embed`).
4.  **Python Embedding**: Extract the embeddable Python environment from the ZIP package to the `python-embed` directory.
5.  **Copy Source Code**: Copy source code to the `app` directory. The `scripts` directory is copied using `robocopy` to specifically exclude development-related subdirectories such as `__pycache__`, `.vscode`, `node_modules`, `src`, and `.vite`, ensuring a smaller package size. Other necessary files like `data`, `docs`, `requirements.txt`, etc., are also copied.
6.  **Create Empty Directories**: Create necessary empty directories like `logs`, `my_translation`, `source_mod` under the `app` directory.
7.  **Copy Installation Scripts**: Copy `setup.bat` and `get-pip.py` to the release directory and embeddable Python directory.
8.  **Activate Conda Environment**: Activate the specified Conda environment to execute the `pip download` command.
9.  **Package Dependencies**: Use the `pip download` command to download all dependencies defined in `requirements.txt` to the `packages` directory of the release package.
10. **Copy Run Script**: Copy `run.bat` to the release directory.
11. **Final Packaging (Optional)**: If 7-Zip is detected, the entire release directory will be compressed into a ZIP file.

#### Legacy ZIP Troubleshooting

*   **`tar` command not found**: Ensure `tar` is installed on your system, or manually extract `python-3.10.11-embed-amd64.zip`.
*   **`python.exe` not found**: Check if `python-3.10.11-embed-amd64.zip` is corrupted or if the path is correct.
*   **`pip download` failed**: Check the `pip_log.txt` file for detailed error messages, ensure network connectivity, and that the Conda environment is correctly activated.
*   **`7z.exe` not found**: If 7-Zip is not installed, the script will skip the automatic compression step, and you will need to manually compress the release directory.

---
