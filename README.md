<div align="center">

  <img src="website/public/assets/remis-logo.png" width="88" alt="Remis">

  <h1>Remis · AI translation for game mods</h1>

  <p><a href="docs/README_ZH.md">简体中文</a> · English · <a href="docs/README_RU.md">Русский</a></p>

  <p>Found a mod you love that isn’t available in your language? Import its folder into Remis to translate it.<br>
  Remis applies your glossary, checks variables and formatting, and reuses your work after each update.</p>

  <p><strong><a href="https://github.com/Drlinglong/Remis/releases/latest">Download for Windows</a></strong> ·
  <a href="https://drlinglong.github.io/Remis/?lang=en#example">Try the Victoria 3 example</a> ·
  <a href="https://drlinglong.github.io/Remis/codex/?lang=en">Use with an AI agent</a></p>

  <sub>Free and open source · Use a local model or connect your own AI provider. Cloud usage may cost money.</sub>
</div>

<p align="center"><strong>Supported game formats</strong></p>
<table align="center">
  <tr>
    <td align="center"><a href="https://store.steampowered.com/app/529340/"><img src="docs/assets/games/victoria-3.jpg" width="48" alt="Victoria 3"></a><br><sub>Victoria 3</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/281990/"><img src="docs/assets/games/stellaris.jpg" width="48" alt="Stellaris"></a><br><sub>Stellaris</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/236850/"><img src="docs/assets/games/europa-universalis-iv.jpg" width="48" alt="Europa Universalis IV"></a><br><sub>Europa Universalis IV</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/394360/"><img src="docs/assets/games/hearts-of-iron-iv.jpg" width="48" alt="Hearts of Iron IV"></a><br><sub>Hearts of Iron IV</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/1158310/"><img src="docs/assets/games/crusader-kings-iii.jpg" width="48" alt="Crusader Kings III"></a><br><sub>Crusader Kings III</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="https://store.steampowered.com/app/3450310/"><img src="docs/assets/games/europa-universalis-v.jpg" width="48" alt="Europa Universalis V"></a><br><sub>Europa Universalis V</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/3215050/"><img src="docs/assets/games/surviving-mars-relaunched.jpg" width="48" alt="Surviving Mars: Relaunched"></a><br><sub>Surviving Mars: Relaunched</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/4348910/"><img src="docs/assets/games/probably-stolen.jpg" width="48" alt="Probably Stolen"></a><br><sub>Probably Stolen</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/294100/"><img src="docs/assets/games/rimworld.jpg" width="48" alt="RimWorld"></a><br><sub>RimWorld · Preview</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/108600/"><img src="docs/assets/games/project-zomboid.jpg" width="48" alt="Project Zomboid"></a><br><sub>Project Zomboid · Preview</sub></td>
  </tr>
</table>

[Check support for your game and installed version](#game-support) · [Browse all features](https://drlinglong.github.io/Remis/features/?lang=en) · [Engineering](#ai-engineering)

## What happens to a game event?

In this example adapted from event 5 of *The Last Roman*, the bundled **Victoria 3** demo, the country depends on who you play. The glossary gives 蕾姆丝 the name **Remis**.

| | Event text |
|---|---|
| Original | 在蕾姆丝的建议下，`[Root.GetCountry.GetName]`的军队已装备`#r 希腊火#!`。 |
| English file | At Remis’s suggestion, `[Root.GetCountry.GetName]` has armed its troops with `#r Greek Fire#!`. |
| Playing as Greece (illustration) | At Remis’s suggestion, Greece has armed its troops with **Greek Fire**. |

The game supplies the country name and shows *Greek Fire* in red. Remis checks the variable and color tags so you can focus on how the line reads.

<p align="center">
  <img src="website/public/assets/review-en.png" width="100%" alt="Side-by-side proofreading of another event from The Last Roman, the bundled Victoria 3 demo">
</p>

## When the mod updates

- **Translate only what changed.** Say a mod now has 1,000 lines, with 26 edits and 12 additions. Keep the other 962 translations exactly as you edited them and focus on the 38 that need work.
- **Keep names consistent.** Start with a bundled game glossary or import your own. Add project terms for the people, places and factions that only exist in this mod.
- **Review in context.** Compare the source, draft and final wording side by side. Jump to flagged lines and correct them before installing the translation.

<table>
  <tr>
    <td width="50%"><img src="website/public/assets/project-en.png" alt="Project status and localization progress"></td>
    <td width="50%"><img src="website/public/assets/glossary-en.png" alt="Glossary management interface"></td>
  </tr>
  <tr>
    <td align="center"><strong>Project state and progress</strong></td>
    <td align="center"><strong>Context and terminology control</strong></td>
  </tr>
</table>

## Download and Quick Start

Open the bundled **Victoria 3**, **Stellaris** or **Europa Universalis V** demo to explore a project before translating your own mod.

1. [Install Remis for Windows](https://github.com/Drlinglong/Remis/releases/latest) and open **Settings → API Settings** to connect a local model or cloud provider.
2. Create a project from your mod folder. Choose the game, original language, target language and glossary.
3. Translate, check flagged lines, then deploy your localization. For Paradox games, enable both mods and load the translation **after** the original.

To report a translation issue, open **Settings → System Maintenance → Export diagnostic bundle**. Review the ZIP before sharing.

[Illustrated walkthrough](https://drlinglong.github.io/Remis/guide/?lang=en) · [FAQ](docs/en/user-guides/faq.md) · [Documentation](docs/documentation-center.md)

<details>
<summary><strong>Paradox Launcher load order</strong></summary>

After deployment, enable both the original mod and the generated localization mod in the launcher. The localization mod must load **after** the original mod.

Common mod directories:

- Victoria 3: `Documents\Paradox Interactive\Victoria 3\mod`
- Stellaris: `Documents\Paradox Interactive\Stellaris\mod`
- Hearts of Iron IV: `Documents\Paradox Interactive\Hearts of Iron IV\mod`
- Crusader Kings III: `Documents\Paradox Interactive\Crusader Kings III\mod`

If the original mod ships duplicated "fake localization" folders, use Remis deployment cleanup or follow the [fake-localization guide](docs/zh/user-guides/fake-localization.md).

</details>

## Ask an AI agent to help

Start Remis, follow the [agent setup guide](https://drlinglong.github.io/Remis/codex/?lang=en), then tell Codex or Claude Code what you want. For example:

> My Victoria 3 mod just updated. Compare it with my last translation. Show me which lines changed and how many translations I can keep. Wait for me before spending money or writing any files.

Remis keeps the project and translation history on your PC. The agent can inspect the project and propose a plan. Enter credentials only in Remis Settings.

<details>
<summary><strong>Advanced agent tools · Cloud Batch, language packs and Chinese conversion</strong></summary>

- **Localize a Probably Stolen mod with an Agent.** Give the agent the original mod folder and target languages. Ask it to inspect the manifest and how the mod loads its text, then show an import plan for native CSV or supported managed text. With approval, Remis can export a standalone language pack that runs alongside the original mod. Before planning, check the `probably_stolen` entry and its `game_support` in `/api/agent/capabilities`. [Language pack guide (Chinese)](docs/zh/user-guides/probably-stolen.md) · [Agent operator reference](.agents/skills/remis-agent/references/probably-stolen.md)
- **Submit a cloud Batch and collect it later.** Configure OpenAI or OpenRouter in **Remis Settings → API Settings**. Ask the agent to check `batch_jobs.supported`, then show a Batch plan for supported project files with a frozen glossary before paid submission. Once the provider accepts the job and Remis saves its ID, the provider can keep running while your PC is off. Restart Remis to collect and validate the results, then approve any write-back separately. [Native OpenAI Batch Skill](.agents/skills/remis-native-batch/SKILL.md) · [Advanced API availability](docs/zh/developer/advanced-agent-policy.md)
- **Convert Simplified, Traditional or regional Chinese wording.** Ask the agent to preview the conversion with the replacement rules and protected terms you specify, then review the result before applying it. Remis uses an online conversion service and requests authorization before sending text. [Conversion Skill](.agents/skills/remis-chinese-conversion/SKILL.md)

These workflows use the local **Agent API** and have no desktop controls. **Remis Copilot** is the assistant inside the desktop app for product help and supported project actions. Ask the external agent to run `/api/agent/preflight` and check `/api/agent/capabilities` for available workflows.

</details>

## Game support

- **Paradox games** — Import localization files, check game-specific syntax and build a translation mod. [Game and format guide (Chinese)](docs/zh/user-guides/multi-game-localization.md)
- **Surviving Mars / Relaunched** — Import an FPK and export a multilingual companion or a complete mod copy. Upload to the Workshop manually through the Mod Editor. The bundled reference glossary covers nine target languages, including Russian, German and Simplified Chinese. [Guide](docs/en/user-guides/surviving-mars.md) · [FPK extractor](https://github.com/Drlinglong/remis-fpk)
- **Probably Stolen** — The installer includes an editable reference glossary with 851 candidate terms in eight languages. From v3.7.0, an Agent can import native CSV or supported managed text and prepare a standalone language pack to enable alongside the original mod. [Glossary data](assets/release_glossaries/probably_stolen/glossary_candidate.json) · [Agent operator reference](.agents/skills/remis-agent/references/probably-stolen.md)
- **Victoria 3** — From v3.7.0, use sample values to read translations in **Proofreading** and inspect supported game or mod interfaces under **Tools**. Check final layouts in game. [Preview guide (Chinese)](docs/zh/user-guides/vic3-preview.md)
- **RimWorld and Project Zomboid** — Preview support. Generated packages still need in-game verification.

<details>
<summary><strong>More tools for translators and mod authors</strong></summary>

| Capability | What the user gets |
|---|---|
| **Project-centric localization** | Import a mod, create a project, translate, review, track updates, and deploy from one desktop workspace |
| **Provider-flexible inference** | Use Gemini, OpenAI, Anthropic, DeepSeek, Grok, Qwen, NVIDIA NIM, Ollama, LM Studio, vLLM, and other compatible endpoints |
| **Terminology control** | Global, game, and project glossaries with fuzzy search, phonetic search, abbreviation recognition, and explicit precedence |
| **Professional proofreading** | Side-by-side source/translation review, patch-based editing, history, diagnostics, and human approval |
| **Neologism Tribunal** | Mine source-grounded terminology candidates, review duplicates and meanings, then promote approved terms into project glossaries |
| **Agent Workshop** | Scan localization structure, diagnose format failures, and run bounded repair workflows |
| **Task Center** | Follow active work, inspect persisted run history and item-level outcomes, and return to the exact project or review step |
| **Model Arena** | Compare two or three configured models anonymously on the same source sample before choosing a translation recipe |
| **Incremental updates** | Detect source changes, reuse approved work, resume interrupted tasks, and avoid retranslating unchanged entries |
| **Official reference libraries** | Build local SQLite indexes from supported Steam installations, reuse exact official translations, and maintain each game's library from System Maintenance ([guide](docs/zh/user-guides/reference-library.md)) |
| **One-click deployment** | Build and install a localization mod with the load-order rules Paradox games require |
| **International interface** | 11 UI languages across the desktop application |

[Explore Project Archive, shell languages and Steam Workshop publishing tools](https://drlinglong.github.io/Remis/features/?lang=en)

</details>

## How Remis handles a translation

[Explore the engineering diagrams](https://drlinglong.github.io/Remis/engineering/?lang=en) · [Jump to the code](#engineering-stack)

### Project lifecycle

Each project tracks the source mod, languages, glossaries, checkpoints, generated files, review decisions and deployment history.

<p align="center">
  <img src="website/public/assets/project-management-workflow.svg" width="92%" alt="Animated project management workflow">
</p>

### Incremental translation and memory reuse

When a mod updates, Remis compares source state, reuses approved translations, preserves translation memory, and sends only changed or missing work back through the model pipeline.

<p align="center">
  <img src="website/public/assets/incremental-update-workflow.svg" width="92%" alt="Animated incremental translation workflow">
</p>

### Validation and repair

For a flagged entry, the repair agent sees the original line, current translation, glossary and validation report. Remis checks the proposed edit again before you review it.

<p align="center">
  <img src="website/public/assets/agentic-repair-workflow.svg" width="92%" alt="Animated agentic repair and validation workflow">
</p>

## AI Engineering

| System capability | Engineering evidence |
|---|---|
| **LLM orchestration** | Provider abstraction across hosted APIs and local OpenAI-compatible runtimes, with configurable batching, concurrency, RPM limits, retries, and resumable execution |
| **Context engineering** | Project metadata, mod description, global and game glossaries, translation memory, parent context, validator diagnostics, and task state are assembled at the point of use |
| **Project Archive** | Source localization becomes traceable project, entity, and event knowledge; immutable Context Releases preserve provenance, draft ancestry, staleness, and the exact version selected for reuse |
| **Structured generation** | Typed Pydantic/PydanticAI contracts, schema validation, native function calling, constrained tool selection, provider response parsing, and explicit failure propagation |
| **Agentic AI workflows** | A localhost Agent API for Codex, task-backed Agent Workshop repairs, and a shipped Copilot with model-selected read tools, typed workflow planning, approval-gated execution, persistent sessions, and task handoff |
| **Reliability layer** | Deterministic Paradox-format validators, repair loops, checkpoint recovery, incremental reuse, persisted Task Center history, WebSocket and REST task recovery, and human review |
| **LLMOps, evaluation & observability** | Frozen translation and repair fixtures exercise production prompts, glossary injection, parsers, validators, latency, structured-output failures, and over-editing behavior |
| **Desktop product engineering** | Tauri 2 + React 19 + FastAPI + SQLite, packaged together as a Windows desktop application |

## Approval-gated Agent System

Remis 3.1.1 introduced a localhost Agent API and a repository-local operator Skill so Codex can inspect, plan, validate, and monitor localization through Remis instead of bypassing the product with direct filesystem edits.

1. **Preflight** — the Agent checks the running Remis version, provider readiness, and the latest official GitHub Release before starting a workflow.
2. **Inspect and plan** — read-only endpoints return bounded project state, validation summaries, persisted job state, and explicit `allowed_actions`.
3. **Approve** — paid translation, model-backed repair, export, deployment, and overwrite remain blocked until the user approves the exact action.
4. **Execute and verify** — Remis owns file access and workflow execution; the Agent reports completion only from persisted state, validation evidence, and output paths.

[Agent API quickstart](docs/en/developer/agent-api-quickstart.md) · [Remis Agent Skill](.agents/skills/remis-agent/SKILL.md)

## Retrieval-Augmented Generation & Context Engineering

Remis has a defined **Micro-RAG** architecture for product help and localization support. The knowledge boundary separates three different context domains:

- **User knowledge corpus** — versioned guides, troubleshooting, provider setup, deployment, glossary, proofreading, and error documentation.
- **Agent operation contract** — tool descriptions, allowed actions, approval rules, and refusal boundaries.
- **Project context** — the user's selected mod, files, language pair, terminology, checkpoints, and task state.

Copilot selects help packs for the current page and question, then cites its sources. The **Project Archive** connects characters, events and terms to the files they came from. A project can pin a version of this context and detect when the underlying sources change. [Project Archive guide](docs/en/user-guides/project-archive.md)

## Evaluation-first AI

The [Aventine benchmark](https://drlinglong.github.io/remis-aventine/) lets you inspect translation samples and compare model results.

The benchmark runs Remis production prompt construction, glossary injection, structured parsing, repair prompts, marker recovery, and game-specific validators against frozen translation and repair cases. It records:

- structural-output failures separately from API failures;
- terminology and contextual disambiguation;
- placeholder, variable, color-tag, quote, and line-break integrity;
- repair success and validator clear rate;
- whether a repair model damages text that was already correct;
- generation latency and model/runtime configuration.

The first local-model study evaluated four models on seven frozen cases and exposed meaningful differences between language quality, formatting stability, latency, contextual glossary use, and repair restraint. See the [benchmark design](docs/zh/developer/translation_quality_benchmark.md) and [first engineering report](docs/zh/developer/translation_quality_benchmark_report_2026-07-15.md).

## System Architecture

<p align="center">
  <img src="docs/assets/readme/remis-ai-system-architecture.webp" width="100%" alt="Remis AI system architecture: approval-gated Copilot, local project state, Micro-RAG knowledge layer, provider orchestration, typed model output, deterministic validation, bounded repair, human review, deployment, evaluation, and observability">
</p>

The trust boundary is deliberate: models may propose, translate, classify, and repair, but Remis owns file access, argument validation, workflow execution, and every write.

## Engineering Stack

```text
Tauri 2 / Rust
└── React 19 + Mantine desktop interface
    └── FastAPI application services
        ├── Agent API + approval-gated Copilot/PydanticAI workflows
        ├── Provider abstraction and prompt/context assembly
        ├── Translation, proofreading, incremental update, and repair workflows
        ├── Paradox parsers, builders, and deterministic validators
        └── SQLite + SQLAlchemy repositories, checkpoints, and task state
```

Useful entry points:

- [`scripts/core/copilot/`](scripts/core/copilot/) — agent planning, context budgets, tools, sessions, actions, and workflow gates
- [`scripts/core/`](scripts/core/) — model handlers, parsing, glossaries, project state, repair, and translation services
- [`scripts/react-ui/src/`](scripts/react-ui/src/) — React desktop product and Copilot workflow surfaces
- [Translation benchmark runner](scripts/developer_tools/evaluate_translation_quality.py) — reproduce translation and repair evaluations
- [`tests/`](tests/) — backend, workflow, regression, benchmark, and provider contract tests
- [`docs/`](docs/) — user guides, engineering notes, release evidence, and architecture decisions

## Design Principles

- **Model output is untrusted input.** Parse it, validate it, diagnose it, then decide whether it can proceed.
- **Agents propose; the product authorizes.** Tool boundaries, side effects, and approval belong to Remis.
- **Context is a system, not a longer prompt.** Retrieve only the project state, terminology, history, and documentation required for the current decision.
- **Local project control and model location are separate choices.** User state remains managed locally while inference may be cloud-hosted or local.
- **Human review is part of the architecture.** Quality-sensitive localization ends with an accountable reviewer, not a confidence score.
- **Evaluation must be reproducible.** Model, provider, prompt, context, glossary, decoding, validators, repair policy, cost, and latency form one versioned recipe.

## Contributing

Issues, pull requests, evaluation cases, provider integrations, glossary improvements, and documentation contributions are welcome. Start with the [documentation center](docs/documentation-center.md) and open an [issue](https://github.com/Drlinglong/Remis/issues) before proposing a large workflow change.

## License

Remis uses a dual-license model:

1. Source code (`.py`, `.jsx`, `.rs`, and related files): [AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html)
2. Data and documentation (glossaries, Markdown, and related assets): [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)

Glossaries include community knowledge from Victoria 3 Localization, Morgenröte Chinese, Better Politics Mod CN, Milk Localization, Pigeon Group, Shrouded Regions, and the L-Network Stellaris Mod Collection.

If Remis helps you publish a localization on the Steam Workshop, a mention and link back to `https://github.com/Drlinglong/Remis` are appreciated.

---

<div align="center">
  <strong>Built for translators who want control, and for AI systems that need constraints.</strong>
  <br>
  <i>Roma Invicta!</i> 🦅
</div>
