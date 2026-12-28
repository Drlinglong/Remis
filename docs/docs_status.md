# Documentation Status

这份文件用于说明 `docs/` 中哪些文档更适合当作当前入口，哪些更适合当作历史记录或专题实现笔记。

## 轻量状态字段

本页是文档状态的中央登记入口。为了避免每份文档复制一套容易漂移的元数据，优先按路径
和下表登记；只有历史文档需要在文件开头额外写明替代文档。

| 字段 | 可用值 | 含义 |
|---|---|---|
| `status` | `current` / `draft` / `historical` | 文档能否作为当前事实使用；不等同于功能是否已向用户开放 |
| `audience` | `user` / `product` / `developer` / `agent` | 主要读者 |
| `canonical_for` | 功能或规则名 | 该文档负责回答的唯一问题 |
| `superseded_by` | 相对路径 | 历史文档的现行替代；当前文档可省略 |
| `copilot_scope` | `user-help` / `agent-planning` / `excluded` | 可进入哪一层语料 |
| `last_verified` | 版本号或日期 | 最近一次按实现核验的基线 |

### 路径默认值

套壳项目维护的现行用户指南为 [中文](zh/user-guides/shell-languages.md) /
[English](en/user-guides/shell-languages.md)，`last_verified: 2026-09-11`。
规则是强烈建议独立项目、非阻塞提示；不增加创建项目的必填配置，也不强制单语言。

面向用户的指南和从中生成的 Agent 回答，应先说明实际影响与操作建议，再按用户追问解释技术细节。API 参考和开发契约供 Agent 判断能力，不应原样复制内部术语给普通用户。套壳提示已覆盖现有 11 种界面语言。

多游戏用户指南 `docs/zh/user-guides/multi-game-localization.md` 是桌面 Help Copilot 的 `user-help` 入口；Agent 的唯一 API 规范仍是 `.agents/skills/remis-agent/references/api-workflow.md`，本地游戏支持以运行时 `game_support` 响应为准。当前格式证据和离线/运行时边界见 `docs/zh/developer/multi-game-adapters.md` 与相邻游戏证据笔记；这些开发笔记不进入普通用户答疑语料。

Surviving Mars 专属中文指南 `docs/zh/user-guides/surviving-mars.md` 是 CSV、隔离 FPK 准备、`text_only`/`source_copy` 对照、多语言本地交付、安装和手动发布的用户与 Help Copilot 入口；English companion 位于 `docs/en/user-guides/surviving-mars.md`。五列表头和 CSV 不变量由 `game_support.csv_contract` 提供；已有 CSV 轻量包接口由 `translation_package` 提供，完整准备/源码副本/文本包/高级运行时覆盖接口由 `source_pipeline` 提供。不要在其它指南维护第二份易漂移的字段表。桌面聊天只解释和引导；计划、审批和执行通过项目界面或 Agent API 完成。此游戏新 FPK 项目尚无专用可视化校对工作区，但格式校验和 Agent 定点读写可用。运行时覆盖不是普通 UI 选项，候选计数不代表完整覆盖，所有交付仍需游戏内验证。

[3.2.1 早期开发记录](zh/developer/release-v3.2.1-early-development.md) 已标记为历史材料：
`status: historical`，`audience: developer`，`copilot_scope: excluded`，
`last_verified: 2026-09-29`。其“未发布/不自动解包”陈述仅描述早期阶段；
`superseded_by: zh/user-guides/surviving-mars.md`。正式发布信息见
[v3.2.1 Release](https://github.com/Drlinglong/Remis/releases/tag/v3.2.1)。
`archive/release_notes/` 仅保存已发布或历史版本说明；发布后是否生成归档副本必须是显式的
文档治理步骤。

| 路径 | status | audience | copilot_scope | canonical_for |
|---|---|---|---|---|
| `zh/developer/probably-stolen-adapter-research.md` | historical | developer, agent | excluded | 2026-09-29 早期生态与格式调查；由当前实现契约和补丁选择指南替代 |
| `zh/developer/probably-stolen-agent.md` | current | developer, agent | excluded | Probably Stolen 实现与覆盖限制；历史验证段落按日期解读 |
| `zh/developer/probably-stolen-runtime-and-patch-selection.md` | current | developer, agent | excluded | 游戏文本加载路径及 native / managed / 专用适配器选择；2026-10-31 核验 |
| `zh/developer/probably-stolen-validation-20261031.md` | current | developer, agent | excluded | Cyber 1.4.140 日语、法语用户实测与具体运行时身份，不外推通用支持 |
| `zh/user-guides/probably-stolen.md` | current | user | user-help | 独立语言包的玩家操作、重启、更新与失败反馈 |
| `../.agents/skills/remis-agent/references/probably-stolen.md` | current | agent | excluded | Probably Stolen 的 Agent API 操作流程；由 api-workflow.md 路由至此 |
| `zh/user-guides/translation-collections.md` | current | user | user-help | 同一游戏多个项目的合集管理、输出预览、审批、本地导出与手动 Steam 发布边界 |
| `zh/developer/mars-lua-localization-workflow.md` | current | developer, agent | excluded | 隔离 FPK 准备、稳定 ID、复核后的源码改造、两种常规交付与高级 API 运行时覆盖；运行时需游戏验收 |
| `zh/developer/mars-pipeline-acceptance-2026-09-25.md` | current | developer | excluded | Exotic Minerals Expanded 的本地准备、翻译校验、静态源副本验收证据及未完成的游戏验证 |
| `zh/developer/mars-unpack-probe.md` | current | developer | excluded | 社区旧解包器探测及独立 FLPK v1 读写边界；全资源恢复证据与社区分发准备 |
| `docs/zh/user-guides/**` | `current` | `user` | `user-help` | 用户何时使用、如何操作、失败后怎么办 |
| `docs/zh/product-intent-<feature>.md` | `current` | `product`, `agent` | `agent-planning` | 为什么存在、产品边界、明确非目标 |
| `docs/zh/product-intent-template.md` | `current` | `product`, `agent` | `excluded` | 文档治理模板，不是具体功能事实 |
| `docs/zh/developer/*-contract.md` | `current` | `developer`, `agent` | `agent-planning` | 当前实现、实现差距、回归门禁 |
| `docs/zh/copilot/agent-operations.md` | `current` | `agent` | `excluded` | 固定 system/tool 能力说明，不通过 RAG 检索 |
| `docs/zh/copilot/rag-corpus-boundary.md` | `current` | `developer`, `agent` | `excluded` | 语料准入规则本身 |
| `docs/archive/**` | `historical` | 按文档而定 | `excluded` | 历史背景，不作为当前事实 |

未被明确登记的专题文档默认是参考材料，`copilot_scope: excluded`。需要进入语料时，先把它
改造成对应的用户指南、产品意图或开发契约，而不是直接扩大目录白名单。

Probably Stolen 文档最近按 2026-10-31 开发分支核验；`current`不代表已发布到正式安装包。
用户指南可作为 user-help 材料，登记本身不改变 RAG 白名单或自动触发索引。
具体操作字段由 `api-workflow.md` 链接的游戏专用参考维护，架构指南不维护第二份请求 schema。

第一轮治理完成的核心模块以 3.1.0 为 `last_verified`：翻译主流程、部署、校对、术语表、
Model Arena、Task Center 和智能工坊。

3.2.0 发布治理新增并核验：Project Archive 用户入口与档案证据边界、Agent / Copilot
stable/preview 通道、Action Registry、Agent capability/preflight，以及 Task Center 的
检查点恢复和协作取消语义。长档案分析质量仍需真实语料抽查，不因任务成功而自动视为内容正确。

第二轮功能覆盖以 2026-07-31 代码为 `last_verified`：项目管理、Mod 监控与封面图生成器。
这三组文档已分别形成产品意图、用户指南和开发契约；契约中的“当前差距”不是当前能力，
不得被 Copilot 当作已经实现。

## 建议优先阅读

### 当前入口

- 根目录 `AGENTS.md`（仓库协作与安全规则）
- `docs/documentation-center.md`
- `docs/zh/index.md`
- `docs/en/index.md`
- `docs/archive/README.md`

### 产品意图与开发契约

- `docs/zh/product-intent-template.md` — 产品负责人问答与 Agent 核验模板
- `docs/zh/product-intent-project-file-discovery.md` — 已填写的文件发现示例
- `docs/zh/product-intent-project-management.md` — 长期项目身份、生命周期、删除和 Agent 边界
- `docs/zh/developer/project-management-contract.md` — 项目当前数据流、删除副作用与实现差距
- `docs/zh/product-intent-translation-workflows.md` — 初次与增量翻译产品意图
- `docs/zh/developer/translation-workflow-contract.md` — 当前代码事实、目标边界与测试门禁
- `docs/zh/product-intent-deployment.md` — 部署目标、确认边界与明确非目标
- `docs/zh/developer/deployment-contract.md` — 部署当前实现、产品差距与测试门禁
- `docs/zh/product-intent-proofreading.md` — 校对目标、人工定稿优先级与功能边界
- [Agent 翻译审校意图契约](zh/product-intent-agent-translation-review.md) · [实施计划](zh/developer/agent-translation-review-plan.md) — 独立试用，未接入正式校对台
- `docs/zh/developer/proofreading-contract.md` — 文件级保存、冲突保护、Issue #149 与已知缺陷
- `docs/zh/product-intent-glossary.md` — 术语范围、上下文优先、确认边界与非目标
- `docs/zh/developer/glossary-contract.md` — 当前优先级、数据副作用、实现差距与测试门禁
- `docs/zh/product-intent-model-arena.md` — 小样选模、人工投票、确认与禁止副作用
- `docs/zh/developer/model-arena-contract.md` — 抽样、执行、匿名、历史、导出与当前边界
- `docs/zh/product-intent-task-center.md` — 后台任务收件箱、处理语义与主页信息架构边界
- `docs/zh/developer/task-center-contract.md` — 持久化状态、详情摘要、历史与 Agent 消费契约
- `docs/zh/product-intent-reference-library.md` — 官方译文复用、维护交互与数据删除边界
- `docs/zh/developer/reference-library-contract.md` — 精确匹配、SQLite 索引、进度任务与回归门禁
- `docs/zh/product-intent-agent-workshop.md` — 格式安全护栏、自动写回、有限重试与明确非目标
- `docs/zh/developer/agent-workshop-contract.md` — 扫描、模型修复、逐条写回、实现差距与测试门禁
- `docs/zh/product-intent-project-tracking.md` — 本地化文件只读监控、告警与 Agent 边界
- `docs/zh/developer/project-tracking-contract.md` — SHA 快照、调度、确认和生命周期差距
- `docs/zh/product-intent-thumbnail-generator.md` — 封面编辑、项目资产与禁止写源目录
- `docs/zh/developer/thumbnail-generator-contract.md` — 当前前端实现、输出格式与项目集成门禁

### 当前协作与维护

- `docs/zh/developer/refactor_decision_guide.md`
- `docs/zh/developer/ci-setup.md`
- `docs/zh/developer/development-setup.md`
- `docs/zh/developer/build-release-script-guide.md`
- `docs/zh/developer/feature_flags.md`

### Remis Agent / Copilot 产品契约与 3.2.0 发布通道（#132）

面向普通用户的同一聊天入口：Copilot 负责帮助答疑，Agent 负责把自然语言目标整理成待批准
的 Remis 工作流。它不是开发者编码助手，也不能直接改文件。3.2.0 stable 与 Agent Preview
均提供入口，但仍不支持通用多步骤编排和聊天内可靠终态总结；能力以 Action Registry、Agent
capabilities 和持久化 Task Center 状态为准。

- `docs/zh/product-intent-agent-copilot.md` — 用户价值、统一入口、确认、成功标准与公开目标
- `docs/zh/user-guides/remis-assistant.md` — 普通用户如何提问、批准计划和判断真实完成
- `docs/zh/developer/agent-copilot-contract.md` — 当前入口、Registry、计划执行、终态与差距
- `docs/zh/copilot/README.md` — 双层语料与固定操作契约入口
- `docs/zh/copilot/rag-corpus-boundary.md` — `user-help` 与 `agent-planning` 双层语料边界
- `docs/zh/copilot/agent-operations.md` — Agent 可提议的操作、禁止项、GitHub 反馈引导

注意：`docs/zh/developer/**` **不进入用户答疑语料**。只有命名为 `*-contract.md` 的现行
开发契约可进入独立的 `agent-planning` 语料；其他开发文档默认排除。

与 #132 Help 语料直接相关的用户短文（优先索引）：

- `docs/zh/user-guides/getting-started.md`（项目制入门，先建项目再翻译）
- `docs/zh/user-guides/project-management.md`
- `docs/zh/user-guides/incremental-update.md`
- `docs/zh/user-guides/import-existing-translations.md`
- `docs/zh/user-guides/provider-setup-index.md`
- `docs/zh/user-guides/one-click-deploy.md`
- `docs/zh/user-guides/fake-localization.md`
- `docs/zh/user-guides/proofreading.md`
- `docs/zh/user-guides/agent-workshop.md`
- `docs/zh/user-guides/glossary.md`
- `docs/zh/user-guides/model-arena.md`
- `docs/zh/user-guides/task-center.md`
- `docs/zh/user-guides/reference-library.md`
- `docs/zh/user-guides/remis-assistant.md`
- `docs/zh/user-guides/multi-game-localization.md`（多游戏格式识别、增量复核和手动安装边界）
- `docs/zh/user-guides/project-tracking.md`
- `docs/zh/user-guides/tools-thumbnail-generator.md`
- `docs/zh/user-guides/logs-and-diagnostics.md`
- `docs/zh/user-guides/error-catalog.md`
- `docs/zh/user-guides/surviving-mars.md`（CSV 与隔离 FPK 准备、多语言本地交付、安装发布和当前校对边界）
- `docs/zh/user-guides/faq.md`（已按客户端工作流修订）

## 作为专题参考阅读

这类文档通常有价值，但更适合在修改对应模块时按需查阅：

- 响应解析相关重构说明
- 并行处理相关实现说明
- 标点处理、动态验证器、Gemini CLI 集成等专题文档

## 作为历史记录阅读

以下文档可能仍有背景价值，但不应默认当作“当前事实”：

- `docs/agent.md`
- `docs/en/agent.md`
- 一些较早的架构总览文档
- 某些面向特定版本或特定发布阶段的报告
- `docs/archive/` 下的归档文档
- `docs/archive/developer-history/` 下的开发历史文档
- 已弃用的 `incremental_update_mvp_checklist.md`
- 增量更新 MVP 状态、Model Arena 实施计划和格式提示词改造等阶段快照

## 使用原则

- 当前行为与实现事实以代码和测试为准。
- 仓库协作、安全边界和验证要求以根目录 `AGENTS.md` 为准。
- 当某份文档明显描述的是一次重构或一次版本演进，应将其视为“历史决策记录”，而不是永久规范。
- 当一份文档已移动到 `docs/archive/`，说明它已退出主入口，不再作为默认阅读材料。
- Copilot 答疑只读 `user-help`；Agent 规划只读 `agent-planning`，并以当前开发契约限制可执行能力。
