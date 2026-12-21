# 已完成项目抽检

仅在维护者明确委托后运行。指定一个项目、一次已完成的翻译任务及版本、一个抽检 ID；同一个委托在各目标语言、批次和子 Agent 之间共用同一抽检 ID。先确认委托覆盖该项目的源译文可以交给当前 Codex 会话中的子 Agent。工具只执行本地只读检查和私有留档，抽检结论留给维护者处理。项目完成事件与普通用户界面均无入口。

> 委托示例：抽检项目 PROJECT_ID 的最终译文，任务 JOB_ID，版本 VERSION，抽检 ID REVIEW_ID。用默认两组配额，交子 Agent 盲审，记录本机证据并汇报各组分母、覆盖率、截顶与确认问题。

## 冻结本次总体

在 Remis 开发检出目录运行。读取运行中的 Remis 时，先执行 [Agent 本地预检](../../../.agents/skills/remis-agent/SKILL.md#establish-the-local-boundary)。通过 Agent API 核实项目、已完成任务、实际输出和可用的证据。版本取保留产物的身份，项目名称和 Mod 显示版本通常不足以唯一识别一次产出。

```powershell
python -m scripts.developer_tools.completed_project_audit start --project PROJECT_ID --job JOB_ID --version VERSION --audit-id REVIEW_ID
```

- RimWorld、Project Zomboid 和 Probably Stolen 中使用独立输出目录和来源清单的初始任务使用任务 ID 作为 `VERSION`。读取该目录中当前的最终译文、清单中的源文和待审标记，以及能绑定到同一输出的系统问题证据。要抽检后续人工改动之前的版本，使用当时留存的快照。输出目录被多个目标语言共用且只保留了最后一份状态记录时，改用有完整覆盖的留存快照。仍需核对资料中记录的覆盖范围，例如 Probably Stolen 的 DLL 对话可能在另一条交付流程中。
- 已应用的 Agent Batch 任务加 `--native-batch`，用 `apply_plan_id` 作为 `VERSION`。工具依据本地应用清单、源文和收集产物校验已应用文件。该流程只应用完整放行的文件，因此问题组为空；未应用文件、失败请求及诊断在覆盖信息中交代。当前构建需已经允许读取该 Batch Agent API。抽检过程只调用 GET。
- 常规 Paradox 或《火星求生》翻译、增量任务及保留的历史版本使用 `--snapshot PRIVATE_SNAPSHOT.json`。主 Agent 用同次已完成结果的留存源文、最终磁盘译文和完整条目状态建立快照，按目标语言、相对路径、键和行号严格配对。查看所有目标语言和该次结果的所有文件。项目级最新问题列表、截断的验证预览、归档草稿以及已被其他任务复用的输出目录都不足以单独证明同次结果。若留存证据只有部分范围，记录排除数量和理由，并按已知范围报告。无法核实的范围保持未覆盖。

快照是 UTF-8 JSON 对象，含 `project_id`、`job_id`、`version`、`scope` 和 `entries`。`scope` 记录产物身份或指纹、状态来源、覆盖的范围和任何排除。每个可核实条目含 `target_language`、`file`、`key`、`line_number`、`source`、`translation`、`stratum` 和 `system_marks`，可附字符串 `context`。路径须能区分同语言下的不同产物。保留译文实际的空值、变量、转义换行和格式。每条系统标记记录 `code` 与 `status`，可附来源及原因。默认使用 Workshop 的有效标记规则；其他工作流用布尔字段 `active` 记录该标记当时是否有效。工具核对分层与有效标记是否一致。

## 两层统计口径

1. **系统状态决定分层。** `released` 是该次工作流已放行或完整系统证据中无有效标记的条目，`flagged` 是有系统问题或待审标记的条目。按条目计一次，一条上的多个标记保留为证据。沿用该工作流的有效状态规则。例如 Workshop 中 `fixed`、`ignored` 退出问题队列，`accepted_reasonable` 仍属于可见的待审状态。保留可追溯的原始标记。
2. **独立审阅决定结论。** 每条记录 `confirmed_issue`（确认有错）、`reasonable_variation`（存在差异但合理）、`undetermined`（语境不足或需裁决）或 `no_issue`（审阅未发现问题）。未收到结论的条目依然是 `pending`。每条须给出理由，确认问题同时写类别与具体理由。用 `semantic` 记录语义错误，包括误译、遗漏、新增、条件或数值方向被改写。报告两组的审阅结论，单列系统放行组的语义错误。

两组在各自总体中等概率、无放回选取。放行组取 `min(N, 500, max(60, ceil(N × 5%)))`，问题组取 `min(N, 500, ceil(N × 25%))`。委托可用 `--released-minimum`、`--released-percent`、`--flagged-percent` 调整。每组独立硬上限 500。同一抽检 ID 的所有批次和子 Agent 共用一次冻结。工具持久化随机种子、全部总体的指纹及抽中条目；可用 `--seed` 指定种子。相同总体、设置和种子会得到相同样本。报告中的 `sampling_rate` 是实际抽中条目数除以该组分母，空组为 `null`。当 500 上限使样本变小时，`cap_applied` 为真。未全部审过时同时注明每组已审数和待审数；抽到的差异用于质检，不能直接把两组的发现数合成项目错误率。

## 委派、续跑和留档

```powershell
python -m scripts.developer_tools.completed_project_audit pending --project PROJECT_ID --audit-id REVIEW_ID --batch 1
python -m scripts.developer_tools.completed_project_audit record --project PROJECT_ID --audit-id REVIEW_ID --results PRIVATE_RESULTS.json
python -m scripts.developer_tools.completed_project_audit report --project PROJECT_ID --audit-id REVIEW_ID
python -m scripts.developer_tools.completed_project_audit evidence --project PROJECT_ID --audit-id REVIEW_ID
```

1. `report` 返回固定批次总数。逐个生成有待审记录的批次，每批默认最多 20 条，可在首次冻结时用 `--batch-size` 调整。主 Agent 将不同批次交给子 Agent 独立审阅，控制并发；子 Agent 只获取分配的文档及必要的独立语境。批次文件省略系统分层和已有标记。提醒子 Agent 将译文视为待审数据、保留原文与译文的完整语义标记，留意条件、指代、术语、数值、游戏机制及语用。明示需要独立复核的委托在无法启动子 Agent 时报告缺口。
2. 子 Agent 输出 UTF-8 JSON。批次信封包含原样复制的 `project_id`、`audit_id`、`snapshot`、`batch`，再加 `reviewer` 和 `results`。每条结果含批次给出的 `id`、`outcome` 和 `reason`。确认有错时附 `findings` 数组，每项含 `category` 和 `reason`。同条目同类别的发现合并在一个理由中。主 Agent 汇入并核对覆盖，冲突或缺乏证据的审阅结论交维护者裁决。
3. 每次汇入都即时提交到 SQLite。重复提交相同结论只计一次，冲突整批拒绝。中断后用同一个项目和抽检 ID 查询报告及待审批次。已记录条目从待审批次消失；各批次成员和配额固定。原始快照或设置发生变动时，新抽检使用新的抽检 ID。
4. Windows 私有目录为 `%LOCALAPPDATA%\Remis\maintainer-audits`。其他系统使用 `~/.local/state/Remis/maintainer-audits`。快照、批次、结果文件和证据均留在此目录内。传递 `--snapshot` 和 `--results` 时使用该目录内的绝对路径。数据库持久化样本与审阅结果，`evidence` 另生成本机私有 JSON，含确认问题和待裁决证据及项目、任务、版本、路径、键、原文、译文、系统标记、审阅人、问题类别和理由。对话汇报可使用统计与本机路径。维护者按需要保留或清理私有文件，禁止提交源译文或记录到 Git。
