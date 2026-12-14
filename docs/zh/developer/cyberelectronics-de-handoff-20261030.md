# CyberElectronics 德语翻译交接（2026-10-30）

## 接手位置与边界

- 工作目录：`J:\V3_Mod_Localization_Factory-worktrees\probably-stolen-agent-20261029`
- 分支：`codex/probably-stolen-agent-20261029`。本交接随本轮代码提交；用 `git log -1` 获取提交号。
- 前一提交：`c8147cdd fix(probably-stolen): recover native CSV checkpoints and guide entry retries`。
- 用户本轮要求：提交已完成改动并准备交接。没有要求新建聊天、移动工作树、推送或发布。
- 用户希望独立翻译 Mod 与原 Mod 同时启用，全量复制仅作为最后方案。保留原始 Mod、DLL 和 Workshop 缓存。
- 只使用游戏官方语言：简中、英语、德语、日语、俄语、法语、西班牙语（西班牙）、波兰语。翻译范围排除中文和英文；目前仅德语全量完成，其余语言尚未开始。
- 使用 OpenAI `gpt-6-luna`、高推理、云端并发 10，不设人为输出上限。普通用户不应承担试跑、词典审查或复杂校对操作。

## 已完成成果

德语全量任务 `3d6bbac2-097b-40da-b1bd-81f33363da64` 已完成，4,643 个唯一键齐全。复用 234 条已付费、合格的样本译文，完整翻译请求未再次包含这些原文。

官方词典 290 与模组词典 291 保持分离。模组词典现在有 9 条：2 条维修证书术语、7 条品质术语（含完整词组和短标签）。品质统一为 Standard / Gute Qualität / Premium / Spitzenklasse；“高级”仅在组件品质语境使用 Premium，不能覆盖高级证书或职位语义。“信用点”使用官方 Credits。

自动校对通过 Remis 模型调用和已有 proofreading 保存服务执行，不是从聊天批量导入译文。最初 50 条样本保存 27 项修正；全量后另校对并修正 15 条品质文本。原来 6 项词典提示已逐项检查；全量新增 63 条提示映射到 106 条文本，自动校对修正 50 条、保留 56 条。历史任务提示记录未删除，解析记录和保存回执作为处理证据。

全量过程 7 次响应校验失败涉及 6 条文本，均通过失败条目重试恢复。最终再次检查全部 4,643 条，语法和完整性问题为零。没有完成游戏内渲染或德语母语者验收；本轮没有执行安装或导出。

## 本轮实现

- `scripts/routers/agent_probably_stolen_review.py`：仅深空当铺的批准式术语复核、明确选择样本复用入口。
- `scripts/core/services/probably_stolen_proofread_review.py`：按文档修订、词典、模型配置缓存复核回执；使用既有逐条 ID、格式和完整性契约，只返回通过检查的修正。
- `scripts/core/services/probably_stolen_reuse.py`：精确匹配原文；拒绝原文回填、格式不合格以及冲突译文；保存来源文档修订。
- `translation_reuse.py` 接入样本复用；`translation_task_runtime.py` 将复用种子指纹纳入恢复配置，种子变更不能静默续跑旧检查点。
- 普通翻译 prompt 明确保留每次出现的数字，避免拼写数字导致完整性重试。
- 可迁移模组词典定义位于 `data/terminology/probably-stolen/cyberelectronics-de.json`。
- 没有前端改动，没有增加用户操作步骤。

## 恢复定位信息

全量项目：`65f3b102-e95b-4d4d-802e-05fdb45ffefd`。

德语目标 file_id：`f4b7112d-2258-56f3-ba9a-940d29d72552`。

最终 proofreading 修订：`15759d13b5390ffd7345d2250bd62a2281f003c0d3626e971e5d04a4931078b2`。

相对工作目录的源文件：

`source_mod/prepared-da8438eced624730a42d8a1f1e750297/Localization/zh.csv`

最终目标文件：

`my_translation/de-prepared-da8438eced624730a42d8a1f1e750297--65f3b102-e95b-4d4d-802e-05fdb45f-7f4f9d83a498-f5ea7ec62606/de/Localization/de.csv`

已复用样本来源（不要重新翻译）：

| 条数 | 项目 ID | 文件 ID |
| --- | --- | --- |
| 180 | `f0bf6540-55fe-4000-a198-58bac1cabce5` | `1385ca97-57bc-5c09-a419-a8ed959703ec` |
| 54 | `ed139204-1131-4a83-9bbf-dedfad1b6108` | `cb925dfa-2c65-599d-b363-180ad625e15b` |

样本 CSV 的键曾保留字面引号，因此复用按精确原文匹配，不能按样本键或位置猜测。

## 证据与用量

本地证据目录：`outputs/probably-stolen/multilingual-20261030/full-de/`。

- `final-audit.json`：最终条数、修订、路径与用量。
- `full-integrity.json`：234 条复用、重复付费翻译为零、失败重试记录。
- `six-hints-review.json`：原始六项提示的语境复核结论。
- `full-hint-mapping.json`、`hints-review-result-00.json` 至 `05.json`、`hints-save.json`：106 条校对映射、模型结果和保存回执。
- `full-proofread-final.json`：最终文档快照。
- 每次校对的模型诊断在 `my_translation/probably-stolen-review-<digest>/`。

| 阶段 | 请求数 | 输入 tokens | 输出 tokens | 合计 |
| --- | ---: | ---: | ---: | ---: |
| 德语全量翻译 | 96 | 170,913 | 289,347 | 460,260 |
| 自动校对 | 9 | 38,155 | 32,900 | 71,055 |
| 本轮合计 | 105 | 209,068 | 322,247 | 531,315 |

输出中已包含推理 tokens（翻译 175,845；校对 25,525），不能重复相加。此前样本翻译用量不在上述合计中，未推算金额。

以上运行数据、译文、数据库均为本地忽略文件，不在 Git 提交内。接手必须保留当前工作树；只克隆代码不能恢复这些运行成果。禁止删除或暂存 outputs、my_translation、source_mod、.runtime。

## 验证与待办

提交前已通过 152 项聚焦后端测试、前端 textEncodingIntegrity 测试、Python 架构检查及 diff 空白检查。之前较广的验证为 271 项通过。既有 phonetics 弃用警告未处理。

明确的剩余限制：

1. 术语 review 是同步 HTTP 操作，只有完成回执缓存，没有相同请求的运行中互斥；不得同时提交相同复核请求，否则可能重复计费。推广到普通用户自动流程前应补持久任务与幂等处理。
2. 复核端点最多 60 条，但没有独立的总 prompt token 分批策略。本次操作端按不超过 20 条、约 1,700 原文 tokens 分成 6 批；不要将该端点误认为全量翻译入口。
3. 普通词典的批次计数仍可能对德语复数、变格、复合词误报；不能机械替换全部词形，也不能宣称历史 63 项提示已从任务状态消失。
4. 全量计划预计 94 批，复用后的实际父批次为 89；最终百分比为 100%，4,643 条齐全，批次分母仍有显示偏差。
5. 复用种子指纹是在本次完成后加入恢复配置的。此前已完成任务无需续跑；未来遇到旧配置不匹配应诚实报告，不能删除检查点或伪造配置。
6. 其他五种语言及游戏内安装验收尚未做。接续范围由用户决定，不要重跑已完成德语来测试流程。

## 接手操作

先读当前 AGENTS.md 与 `.agents/skills/remis-agent/SKILL.md`。开发后端是 `http://127.0.0.1:1453`，如需启动使用仓库的 `scripts\developer_tools\windows\run-dev.bat`。测试 Python 为 `K:\MiniConda\envs\local_factory\python.exe`，不要猜其他环境。

每次工作流先调用 `/api/agent/preflight`，再读取项目、任务和文档当前状态。上次 preflight 显示 3.4.0 / v3.4.0，无更新；接手时重新检查。严禁读取或输出 provider 密钥。

读取文档使用 `GET /api/agent/proofread/{project_id}/{file_id}`；保存修正使用 `POST /api/agent/proofread/save`，带最新 base_revision、target_language、明确条目和 approved。多个并行 review 基于同一修订时应合并后一次保存，不要用过期修订逐批覆盖。不要直接编辑目标 CSV 或数据库绕过归档同步。

当前交接无需新增付费调用。用户先前对指定模型与语言的授权应保留，不要反复询问已经授权的动作；对超出范围的动作仍需明确依据。
