<div align="center">

  <img src="website/public/assets/remis-logo.png" width="150" alt="Project Remis logo">

  <h1>Project Remis</h1>

  <p>
    An open-source desktop app to translate game mods, reuse terminology and
    review results before deployment.
  </p>

  <p>
    <a href="https://github.com/Drlinglong/Remis/releases/latest"><img src="https://img.shields.io/github/v/release/Drlinglong/Remis?style=for-the-badge&logo=github&label=Release&labelColor=1a1a2e&color=4ecdc4" alt="Latest release"></a>
    <a href="https://github.com/Drlinglong/Remis/releases"><img src="https://img.shields.io/github/downloads/Drlinglong/Remis/total?style=for-the-badge&logo=github&label=Downloads&labelColor=1a1a2e&color=7d8cff" alt="Total downloads"></a>
    <a href="https://github.com/Drlinglong/Remis/stargazers"><img src="https://img.shields.io/github/stars/Drlinglong/Remis?style=for-the-badge&logo=github&label=Stars&labelColor=1a1a2e&color=f4c95d" alt="GitHub stars"></a>
    <img src="https://img.shields.io/badge/Platform-Windows-0078D4?style=for-the-badge&logo=windows&labelColor=1a1a2e" alt="Windows">
  </p>

  <p>
    <img src="https://img.shields.io/badge/Tauri-2-24C8DB?style=flat-square&logo=tauri" alt="Tauri 2">
    <img src="https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=111827" alt="React 19">
    <img src="https://img.shields.io/badge/FastAPI-Python-009688?style=flat-square&logo=fastapi" alt="FastAPI">
    <img src="https://img.shields.io/badge/PydanticAI-Agent_Workflows-E92063?style=flat-square&logo=pydantic&logoColor=white" alt="PydanticAI agent workflows">
    <img src="https://img.shields.io/badge/License-AGPL--3.0-lightgrey?style=flat-square" alt="AGPL-3.0 license">
  </p>

  <p>
    <a href="#choose-a-workflow"><strong>Choose a Workflow</strong></a> ·
    <a href="#advanced-workflows-with-an-external-agent"><strong>Advanced Agent Workflows</strong></a> ·
    <a href="#retrieval-augmented-generation--context-engineering"><strong>RAG & Context</strong></a> ·
    <a href="https://github.com/Drlinglong/Remis/releases/latest"><strong>Download</strong></a> ·
    <a href="docs/documentation-center.md"><strong>Documentation</strong></a>
  </p>

  <p>
    <a href="docs/README_ZH.md">简体中文</a> ·
    <a href="README.md">English</a> ·
    <a href="docs/README_RU.md">Русский</a>
  </p>

</div>

---

Remis manages mod localization from source import to review and deployment. It uses project context and glossaries during translation, validates output, and saves translations for reuse when a mod updates.

Project files, glossaries, checkpoints, translation history, and review state are managed on the user's machine. Inference is provider-flexible: Remis can use commercial APIs, Ollama, LM Studio, vLLM, or other OpenAI-compatible endpoints.

<p align="center">
  <a href="https://github.com/Drlinglong/Remis/releases/latest"><strong>Download for Windows</strong></a>
  &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/zh/user-guides/getting-started.md"><strong>Beginner Guide</strong></a>
  &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://github.com/Drlinglong/Remis/issues/132"><strong>Agent Roadmap</strong></a>
  &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://drlinglong.github.io/Remis/codex/"><strong>Use with an AI Agent</strong></a>
</p>

## Choose a workflow

- **Translate or update a mod in the desktop app.** Import a supported mod, configure a model and glossary, then translate, validate and proofread. For an updated mod, reuse translations from the previous version. [Desktop walkthrough](#see-the-workflow)
- **Reuse game terminology.** Open **Quality & Terminology → Glossary Manager → `probably_stolen`** to browse the bundled, editable *Probably Stolen* reference glossary. Its 851 candidate terms in eight languages cover item and character names, factions and game mechanics. In the v3.6.1 installer, *Probably Stolen* support is limited to this glossary. The format research covers native CSV, Custom Start and PSApi resources. [Glossary data](assets/release_glossaries/probably_stolen/glossary_candidate.json) · [Glossary guide (Chinese)](docs/zh/user-guides/glossary.md#随-remis-安装的参考词典) · [Mod format research (Chinese)](docs/zh/developer/probably-stolen-adapter-research.md#四类资源与交付边界)
- **Plan and monitor work with an external agent.** Start Remis, then give the setup prompt to Codex or another compatible agent. Ask it to inspect a project, show a translation plan and check the results. The agent calls the local Remis API, and Remis runs the workflow and records the result. [Agent setup and example prompt](docs/en/developer/agent-api-quickstart.md)

## Advanced workflows with an external agent

- **Localize a Probably Stolen mod in a development checkout.** Give the agent the original mod folder and target languages. Ask it to inspect the manifest and how the mod loads its text, then show an import plan for native CSV or supported managed text. With approval, Remis can export a standalone language pack that runs alongside the original mod. Before planning, check the `probably_stolen` entry and its `game_support` in `/api/agent/capabilities`. [Language pack guide (Chinese)](docs/zh/user-guides/probably-stolen.md) · [Agent operator reference](.agents/skills/remis-agent/references/probably-stolen.md)
- **Submit a cloud Batch and collect it later.** Configure OpenAI or OpenRouter in **Remis Settings → API Settings**. Ask the agent to check `batch_jobs.supported`, then show a Batch plan for supported project files with a frozen glossary before paid submission. Once the provider accepts the job and Remis saves its ID, the provider can keep running while your PC is off. Restart Remis to collect and validate the results, then approve any write-back separately. [Native OpenAI Batch Skill](.agents/skills/remis-native-batch/SKILL.md) · [Advanced API availability](docs/zh/developer/advanced-agent-policy.md)
- **Convert Simplified, Traditional or regional Chinese wording.** Ask the agent to preview the conversion with the replacement rules and protected terms you specify, then review the result before applying it. Remis uses an online conversion service and requests authorization before sending text. [Conversion Skill](.agents/skills/remis-chinese-conversion/SKILL.md)

These workflows use the local **Agent API** and have no desktop controls. **Remis Copilot** is the assistant inside the desktop app for product help and supported project actions. Ask the external agent to run `/api/agent/preflight` and check `/api/agent/capabilities` for available workflows.

<p align="center"><strong>Supported game formats</strong></p>
<table align="center">
  <tr>
    <td align="center"><a href="https://store.steampowered.com/app/529340/"><img src="docs/assets/games/victoria-3.jpg" width="48" alt="Victoria 3"></a><br><sub>Victoria 3</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/281990/"><img src="docs/assets/games/stellaris.jpg" width="48" alt="Stellaris"></a><br><sub>Stellaris</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/236850/"><img src="docs/assets/games/europa-universalis-iv.jpg" width="48" alt="Europa Universalis IV"></a><br><sub>Europa Universalis IV</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/394360/"><img src="docs/assets/games/hearts-of-iron-iv.jpg" width="48" alt="Hearts of Iron IV"></a><br><sub>Hearts of Iron IV</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/1158310/"><img src="docs/assets/games/crusader-kings-iii.jpg" width="48" alt="Crusader Kings III"></a><br><sub>Crusader Kings III</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/3450310/"><img src="docs/assets/games/europa-universalis-v.jpg" width="48" alt="Europa Universalis V"></a><br><sub>Europa Universalis V</sub></td>
  </tr>
  <tr>
    <td align="center" colspan="2"><a href="https://store.steampowered.com/app/3215050/"><img src="docs/assets/games/surviving-mars-relaunched.jpg" width="48" alt="Surviving Mars: Relaunched"></a><br><sub>Surviving Mars: Relaunched · Stable</sub></td>
    <td align="center" colspan="2"><a href="https://store.steampowered.com/app/294100/"><img src="docs/assets/games/rimworld.jpg" width="48" alt="RimWorld"></a><br><sub>RimWorld · Preview</sub></td>
    <td align="center" colspan="2"><a href="https://store.steampowered.com/app/108600/"><img src="docs/assets/games/project-zomboid.jpg" width="48" alt="Project Zomboid"></a><br><sub>Project Zomboid · Preview</sub></td>
  </tr>
</table>

<p align="center">
  <a href="https://drlinglong.github.io/Remis/codex/" title="Use Remis with Codex"><img src="docs/assets/readme/chatgpt-mark-light.png" height="28" alt="ChatGPT / Codex"></a>
  &nbsp;&nbsp;
  <a href="https://drlinglong.github.io/Remis/codex/" title="Use Remis with Claude Code"><img src="website/public/assets/vendors/anthropic.svg" height="28" alt="Claude Code"></a>
  &nbsp;&nbsp;
  <a href="https://drlinglong.github.io/Remis/codex/" title="Use Remis with OpenClaw"><img src="website/public/assets/vendors/openclaw.svg" height="28" alt="OpenClaw"></a>
  &nbsp;&nbsp;
  <a href="https://drlinglong.github.io/Remis/codex/" title="Use Remis with Cursor"><img src="website/public/assets/vendors/cursor.svg" height="28" alt="Cursor"></a>
  &nbsp;&nbsp;
  <a href="https://drlinglong.github.io/Remis/codex/" title="Use Remis with Hermes Agent"><img src="website/public/assets/vendors/hermes-agent.png" height="28" alt="Hermes Agent"></a>
  &nbsp;&nbsp;
  <a href="https://drlinglong.github.io/Remis/codex/" title="Use Remis with Google Antigravity"><img src="website/public/assets/vendors/google.png" height="28" alt="Google Antigravity"></a>
</p>

<p align="center">
  <img src="docs/assets/readme/screenshot_en1.webp" width="88%" alt="Remis desktop localization workspace">
</p>


## Game support in 3.2.1

Surviving Mars / Relaunched now has its first stable localization workflow:
import an FPK, translate discovered text, and export one multilingual companion
or complete internationalized Mod copy. Workshop uploads remain manual through
the game's Mod Editor. [Read the guide](docs/en/user-guides/surviving-mars.md).

RimWorld and Project Zomboid adapters are **Preview**, and their generated
packages have not been validated in-game. Existing Paradox workflows remain
available. These labels describe adapter maturity, not complete mod coverage.
[Release notes](docs/zh/developer/release-v3.2.1.md) ·
[Standalone FPK extractor](https://github.com/Drlinglong/remis-fpk).


## See the Workflow

The product story is visible in three loops: organize project state, reuse approved work when a mod changes, and repair model failures without surrendering control.

### Project lifecycle

Projects make localization state explicit: source assets, language pairs, glossaries, checkpoints, generated files, review state, and deployment history belong to one auditable workspace.

<p align="center">
  <img src="website/public/assets/project-management-workflow.svg" width="92%" alt="Animated project management workflow">
</p>

### Incremental translation and memory reuse

When a mod updates, Remis compares source state, reuses approved translations, preserves translation memory, and sends only changed or missing work back through the model pipeline.

<p align="center">
  <img src="website/public/assets/incremental-update-workflow.svg" width="92%" alt="Animated incremental translation workflow">
</p>

### Agentic validation and repair

Broken entries become diagnostic context. The repair agent receives the source, current translation, glossary and validator report, proposes a bounded patch, and loops through verification before a human reviews the result.

<p align="center">
  <img src="website/public/assets/agentic-repair-workflow.svg" width="92%" alt="Animated agentic repair and validation workflow">
</p>

## AI Engineering

Remis treats localization as a stateful AI engineering problem, not a single model call.

| System capability | Engineering evidence |
|---|---|
| **LLM orchestration** | Provider abstraction across hosted APIs and local OpenAI-compatible runtimes, with configurable batching, concurrency, RPM limits, retries, and resumable execution |
| **Context engineering** | Project metadata, mod description, global and game glossaries, translation memory, parent context, validator diagnostics, and task state are assembled at the point of use |
| **Project Archive** | Source localization becomes traceable project, entity, and event knowledge; immutable Context Releases preserve provenance, draft ancestry, staleness, and the exact version selected for reuse |
| **Structured generation** | Typed Pydantic/PydanticAI contracts, schema validation, native function calling, constrained tool selection, provider response parsing, and explicit failure propagation |
| **Agentic AI workflows** | A localhost Agent API for Codex, task-backed Agent Workshop repairs, and a shipped Copilot with model-selected read tools, typed workflow planning, approval-gated execution, persistent sessions, and task handoff |
| **Reliability layer** | Deterministic Paradox-format validators, repair loops, checkpoint recovery, incremental reuse, persisted Task Center history, WebSocket and REST task recovery, and human review |
| **LLMOps, evaluation & observability** | Frozen translation and repair fixtures exercise production prompts, glossary injection, parsers, validators, latency, structured-output failures, and over-editing behavior |
| **Desktop product engineering** | Tauri 2 + React 19 + FastAPI + SQLite, packaged as a real Windows application rather than a notebook or hosted demo |

## Approval-gated Agent System

Remis 3.1.1 introduced a localhost Agent API and a repository-local operator Skill so Codex can inspect, plan, validate, and monitor localization through Remis instead of bypassing the product with direct filesystem edits.

1. **Preflight** — the Agent checks the running Remis version, provider readiness, and the latest official GitHub Release before starting a workflow.
2. **Inspect and plan** — read-only endpoints return bounded project state, validation summaries, persisted job state, and explicit `allowed_actions`.
3. **Approve** — paid translation, model-backed repair, export, deployment, and overwrite remain blocked until the user approves the exact action.
4. **Execute and verify** — Remis owns file access and workflow execution; the Agent reports completion only from persisted state, validation evidence, and output paths.

This is bounded agency, not invisible autonomy. Read operations are allowlisted. Write operations remain server-owned, explicit, expiring, and approval-gated.

The in-product Remis Copilot and its PydanticAI planner are available in the
3.2.0 stable release and the isolated Agent Preview channel. Their actions
remain bounded by the server-side registry and explicit approval gates; the
Agent Preview channel additionally carries developer-only archive evaluation
tools.

### Use Remis with Codex

1. Start Remis and open the [Remis for Codex page](https://drlinglong.github.io/Remis/codex/).
2. Copy the install prompt into Codex.
3. Configure cloud credentials only in **Remis Settings > API Settings**. Never paste an API key into Agent chat. A selected local provider may be keyless.
4. Follow the approval-gated workflow exposed by Remis at `http://127.0.0.1:1453/api/agent`.

Developer entry points:

- [Agent API quickstart](docs/en/developer/agent-api-quickstart.md)
- [Multi-game localization guide](docs/zh/user-guides/multi-game-localization.md)
- [Surviving Mars: Relaunched guide](docs/en/user-guides/surviving-mars.md)
- [Remis Agent Skill](.agents/skills/remis-agent/SKILL.md)
- [OpenAI Build Week](https://openai.com/zh-Hans-CN/build-week/)

## Retrieval-Augmented Generation & Context Engineering

Remis has a defined **Micro-RAG** architecture for product help and localization support. The knowledge boundary separates three different context domains:

- **User knowledge corpus** — versioned guides, troubleshooting, provider setup, deployment, glossary, proofreading, and error documentation.
- **Agent operation contract** — tool descriptions, allowed actions, approval rules, and refusal boundaries.
- **Project context** — the user's selected mod, files, language pair, terminology, checkpoints, and task state.

The Copilot performs model-directed retrieval over allowlisted help packs,
attaches source metadata, and combines it with route and session context in
the 3.2.0 stable release and Agent Preview channel. The next retrieval adapter
adds vector search over the curated user corpus without turning source code,
secrets, developer notes, or arbitrary user files into an undifferentiated
knowledge base.

That boundary matters more than bolting a vector database onto the product. Remis is designed so retrieval improves grounding while deterministic validators and human approval remain authoritative.

The **Project Archive** is the project-context implementation of that idea. It
turns source localization into terminology, entity, and event knowledge;
attaches paths, citations, coverage, and provenance; publishes immutable
Context Releases; and detects when the selected release is stale before
translation reuses it. See the [Project Archive guide](docs/en/user-guides/project-archive.md).

| Knowledge layer | Status |
|---|---|
| Model-selected help packs and source-aware answers | **Available in 3.2.0 stable and Agent Preview** |
| Route context, session memory, and bounded project read tools | **Available in 3.2.0 stable and Agent Preview** |
| Traceable, versioned Project Archive Context Releases | **Available in 3.2.0 stable and Agent Preview** |
| Curated Micro-RAG corpus contract and indexing boundaries | **Architecture complete** |
| Vector retrieval and retrieval evaluation over the user corpus | **Next adapter** |
| Autonomous write access to arbitrary user files | **Explicitly out of scope** |

## Evaluation-first AI

Model quality claims are tested against a reproducible translation-quality benchmark, not inferred from a few attractive screenshots.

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

## Product Capabilities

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

<table>
  <tr>
    <td width="50%"><img src="docs/assets/readme/screenshot_en2.webp" alt="Project status and localization progress"></td>
    <td width="50%"><img src="docs/assets/readme/screenshot_en3.webp" alt="Glossary management interface"></td>
  </tr>
  <tr>
    <td align="center"><strong>Project state and progress</strong></td>
    <td align="center"><strong>Context and terminology control</strong></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/assets/readme/screenshot_en4.webp" alt="Side-by-side proofreading workspace"></td>
    <td width="50%"><img src="docs/assets/readme/screenshot_en6.webp" alt="Model provider configuration"></td>
  </tr>
  <tr>
    <td align="center"><strong>Human-in-the-loop review</strong></td>
    <td align="center"><strong>Cloud or local model inference</strong></td>
  </tr>
</table>

## Download and Quick Start

1. Download the latest Windows installer from [GitHub Releases](https://github.com/Drlinglong/Remis/releases/latest).
2. Launch Remis and configure a cloud API or local model endpoint.
3. Create a project and import the source mod folder.
4. Choose the source language, target language, model, glossary, and execution limits.
5. Run translation, review validator findings, proofread the output, and deploy.

Remis includes demo mods for Stellaris, Victoria 3, and Europa Universalis V so the complete workflow can be explored without preparing a project first.

New to mod localization? Start with the [Chinese beginner guide](docs/zh/user-guides/getting-started.md), the [documentation center](docs/documentation-center.md), or the [FAQ](docs/en/user-guides/faq.md).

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
- [`scripts/developer_tools/evaluate_translation_quality.py`](scripts/developer_tools/evaluate_translation_quality.py) — reproducible translation/repair benchmark runner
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
