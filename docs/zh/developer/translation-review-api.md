# 审校记录与批量采纳

适用于审校开发分支。从 **质量与术语 → Agent 审校** 选择项目。项目页将符合条件的建议排在前面，支持按文件、关键词和处理状态筛选。右上角的一键采纳只写入当前筛选结果中符合条件的建议，数字按意见计数，翻页不缩小选择范围。跨文件保存逐个核实，有未保存草稿的文件跳过，失败和成功分别列出。校对页中的同名按钮保留为当前文件入口。打开界面只读取本机数据。未审、过期和已审无发现分别统计。若没收到任何意见，可以请外部 Agent 按 [审校指南](../../../.agents/skills/remis-translation-review/SKILL.md)审校并将结果留档。

- 点 **显示差异** 后，红色删除线标出从现译移除的内容，蓝色下划线标出建议增加的内容。多处差异可以逐处跳转。原文只用作对照。开关偏好在本次窗口会话内保留。超长且大幅改写的段落会合并显示中部差异。
- 首次使用时，在项目页复制审校指令，交给能访问本机 Remis 的 Codex、Claude Code 或 Hermes。保持 Remis 开启。已有意见时可从页面顶部的引导按钮再次复制。外部工具处理文本前，请确认其服务及隐私设置适合项目。Remis 不内置 Agent 运行时，也不会因复制指令而主动发送文本。
- 等外部工具报告回执已提交，回到原项目点刷新。只在聊天里回复意见不会更新工作台。没有发现的条目也可有回执，留意已审条数。安装版或非仓库环境的 Agent 可从本地 `GET /api/agent/translation-review/guide` 获取最小审校说明和提交示例。服务地址使用当前 Remis 监听的端口。
- 逐条看时，展开查看原文、当时的译文、上下文、理由和建议。采纳、驳回、暂缓可附理由，裁定写入历史。需要自行润色时，可以在原校对台修改并按原流程保存。
- 想直接玩时，用 **全部采纳并保存到文件**。它选中当前文件所有符合条件的待决及已采纳意见。只想保存一部分时用单条按钮，或委托 Agent 挑选。改动写入项目译文，并同步增量归档，不更改完成状态。游戏若使用独立副本，仍需另行部署。
- 可以委托外部 Agent“审校这个项目，留档，把你确认值得改且不冲突的建议全部保存，列出剩余疑点”。这句话授权指定范围内的保存。使用额外付费服务、部署或发布仍需对应授权。
- 暂缓、驳回、意见冲突、疑点、上游问题、纯风格、空改法、部分语法风险和旧版意见都会被挡下。遇到不同改法，先驳回或暂缓其中一条再查看其余候选。静态检查无法判定语义正确，选择全部保存意味着信任审校者对问题的分类和建议。
- 当前只开放可核验的 Paradox 本地化文件写入。同文件中同名键（包括版本号不同的键）按出现顺序审校，所有重名项只读，其余唯一键可以独立保存。原译文无法一一配对、解析异常及源文件定位歧义仍会拦截整份文件。结构化适配器与火星 CSV 仅提供审校预览和记录。归档缺失或不能核对时保存会失败。对照归档时，允许归档中的成对弯双引号在游戏文件中表示为转义直双引号。判断范围限于这类序列化差异，正文变化仍受保护。保存时按当前译文核对引号。格式类建议可单独移除译文值开头的 U+FEFF，或在保持其他文字和引号位置不变时将弯引号配平。变量、转义、标签及作用范围仍按源文检查。已同步进归档的人工定稿没有统一的身份字段，需由用户或审校者排除。GUI 有草稿时先自行处理。外部 Agent 看不到浏览器内存中的草稿。

## 桌面端项目概览

`POST /api/translation-review/{project_id}/overview` 只读。请求体 `{"file_ids":["id1","id2"]}` 接受 1 至 256 个互异的非空文件 ID。响应 `files` 按请求顺序返回，每项含 `file_id`、`view`、`error`。成功时 view 与单文件 compact 结果相同。失败时 view 为空，error 为 `file_not_indexed` 或 `load_failed`。未读文件不能算作审校通过。项目不存在返回 404，选择无效返回 422。

桌面端先请求 4 份，后续每批最多 64 份。旧后端缺少此路由时回退到单文件读取。外部 Agent 仍使用下方接口。

## 外部 Agent 接口

沿用 [本地预检](../../../.agents/skills/remis-agent/SKILL.md#establish-the-local-boundary)。以下路径相对于 `/api/agent/translation-review/{project_id}/{file_id}`，使用项目索引中的译文文件 ID。跨文件按指定范围分别核对和保存，逐文件报告成功与失败。没有跨文件事务。

| 操作 | 结果与边界 |
| --- | --- |
| GET 根路径 | 当前 revision、language、entries、coverage、findings、plan_id、write_blocked。可用 compact=true 省略 entries。条目含可复制证据、范围标记、行号及依赖线索。 |
| GET /validation | 复用 Copilot 的校验报告读取、文件匹配和分类，仅显示可定位到该文件的历史线索。revision_verified 为 false，不能据此认定问题仍存在。 |
| POST /preview | 提交下列报告，返回逐条 checks。材料不符、重复位置或无法唯一定位的局部修改会列出错误，不写入。 |
| POST /submit | 同样的报告，每次 1 至 2000 个条次，整次校验通过才写入回执。失败可保留原报告，核对后仅重交可确认的条目。 |
| POST /decide | 传 plan_id、id、status 和 reason。status 可取 accepted、dismissed、deferred。只记录裁定，返回新计划。 |
| GET /history | 返回裁定时间、通道、理由和关联发现。通道表示请求来源，不认证真实人员身份。 |
| POST /apply | 传最新 plan_id、明确选定的 eligible 发现 ids 和 approved=true。服务重读计划并复核源文、目标和归档，只写选定值。以 verified、applied 和实际重读为准。 |

### 交付前的上下文预审

提交意见后，以该文件最新 GET 结果为准。以下两个 POST 只开放在 Agent 路径。没有有效预审时 GET 返回 `context_review: null`。

1. 向 `/context-preview` 发送 `plan_id` 和该文件全部 eligible 意见的 `ids`。返回 `preview_id`、直接改动数 `changed`、关联条次数 `related` 和模拟后指纹变化的全部 `entries`。逐条比较 source、previous_target 和 target。change 为 target 或 context。未选择全部可采纳项返回 incomplete_selection，受影响位置仍有其他未解决意见返回 unresolved_context。
2. 全部通过后向 `/context-confirm` 发送同一组 `plan_id`、`ids`，以及 `preview_id`、`reviewer`、`entries`。每条只带模拟结果的 key、occurrence、fingerprint。缺失、重复或多余条目都不能通过核对。重新 GET 核对 context_review 的 changed、related 和 reviewer。确认前后当前译文、审校进度不变。
3. 用户仍用原来的保存入口。仅完整采纳同一文件的预审选择时，保存并验证译文和归档后再读文件，比较全部条次的指纹。匹配后在同一个台账事务中记录 applied 决定，激活受影响条目的新回执并清除本文件的预审。部分选择沿用普通保存。文件或意见变动时重新取计划和预审。写入后回读或台账失败时先核对文件与历史，不能盲目重试。

预审按项目和文件隔离，每个文件仅暂存最近一份确认。旧台账首次确认时按需建表。暂存不保存整份模拟文本。

示例中的修订、语言、Key、从 1 开始的 occurrence、原译文、fingerprint 取自 GET。只提交确实看过的条目。无发现显式填空数组，缺失条目不推定通过。

```json
{
  "revision": "<revision>",
  "language": "zh-CN",
  "reviewer": "reviewer A",
  "entries": [{
    "key": "port.1.a:0", "occurrence": 1, "fingerprint": "<fingerprint>",
    "source": "Unless closed, pay 5 gold.", "target": "仅在关闭时支付5金。",
    "context": "港口缴费选项",
    "findings": [{
      "category": "translation", "impact": "high",
      "reason": "支付条件反转，玩家会误判开销。",
      "suggestion": "保留例外条件",
      "edit": {"find": "仅在关闭时", "replace": "除非关闭，否则"}
    }]
  }]
}
```

分类为 translation、format、upstream、uncertain、style。影响为 high、medium、low。每条发现可给完整 replacement，或用一次唯一匹配的 edit，或只写意见。两种修改形式不可并用。意见保留来源，重复提交不会增加已审条次。定位失败的材料可留在[离线报告](translation-review-ledger.md)，不作为线上回执。

## 覆盖与恢复

按项目、文件、语言、Key 和出现序号核对。total 只含成功配对条次，unpaired 另列。reviewed = clean + flagged，remaining = unreviewed + stale。flagged 包括已经裁定过的发现。removed 代表旧回执位置在当前配对集合中消失。人工裁定与静态校验均不计入审校回执。更新译文后，旧发现仍记录 applied，新材料会待复核。

指纹识别原文、译文、同文件内的名称与 _desc、点分数字事件组和一跳 $引用$。重复键按同组内容保守失效。独立条目换行号不影响复用。unresolved_references 提示文件外或未找到的引用。跨文件脚本、外部术语变化以及人工写入 context 的判断依据不受自动追踪。外部证据改变时请重新审对应材料。文件 ID 改变后不自动继承旧文件的裁定。

回执位于应用数据目录 translation-review.sqlite3。无发现条目存位置、指纹及来源，有发现才存证据正文。使用合成的 58 文件、6810 条、137 条发现，首轮约 4.29 MB，原样重交无增长，第二人重复审校约 4.77 MB，再复核 58 条变化约 4.79 MB。备份时关闭 Remis，连同项目、译文和归档保存。离线原型台账独立，不自动导入。

计划冲突请重读，避免重放旧选择。archive_failed 时检查文件和归档，verification_failed 表示可能已写入但未确认，saved_receipt_failed 表示写入已核实但回执保存失败。网络中断同样先重读文件和历史。三者无法共用一个事务。
