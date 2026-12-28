# 使用本地审校台账

玩家可以直接要求「抽查这次更新的事件，保留审校报告，先别改译文」。只想听意见时无需建库。下文供维护者和能操作本地仓库的 Agent 使用。

## 先看一条记录

**高影响 · 翻译问题 · 待裁定**　Harbour / zh-Hans / v2.0-zh.1 / events/port.yml / dock.a / 第 1 次

| 关注点 | 内容 |
| --- | --- |
| 原文 | Unless the port is closed, pay 5 gold. |
| 当前译文 | 只有港口关闭时才支付5金。 |
| 上下文 | 港口事件的付款条件 |
| 为什么有问题 | 原文在关闭时免付。译文把关闭写成付款条件，玩家可能作出相反决定。 |
| 建议 | 如果港口没有关闭，支付5金。 |
| 维护者裁定 | 待裁定。接受建议不代表译文已经更新。 |

实际 Markdown 报告将原文、译文与建议放在单独的文本块里，以保留游戏标记、管道及换行。

## 从已有意见生成报告

这是源码仓库里的离线开发工具。它使用独立的 SQLite 文件，不接管 Remis 项目，不调用模型，也不修改译文。原文、译文和裁定会以明文保存在本地，请把文件放在私有目录。示例在仓库根目录用 PowerShell 7 和 Python 3.10+ 执行。

```powershell
$dir = Join-Path $env:LOCALAPPDATA 'RemisReviewExample'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$db = Join-Path $dir 'harbour.sqlite'
python -m scripts.developer_tools.review_ledger --db $db import scripts/developer_tools/review_ledger/example.json
python -m scripts.developer_tools.review_ledger --db $db report Harbour zh-Hans
```

查看报告中的问题 ID 后再裁定。以下假设新建示例库的第一条就是付款问题。只有维护者或经其授权的操作者代为记录决定。

```powershell
python -m scripts.developer_tools.review_ledger --db $db decide 1 accepted --reason "已核对条件，等待编辑译文"
python -m scripts.developer_tools.review_ledger --db $db report Harbour zh-Hans | Set-Content -Encoding utf8 (Join-Path $dir 'review.md')
```

可选状态有接受 `accepted`、驳回 `dismissed`、暂缓 `deferred`。核对实际文件是单独的工作。只读审校不触发任何保存译文的流程。

## 记录约定

- [JSON 示例](../../../scripts/developer_tools/review_ledger/example.json) 是交付格式。审校者可以自由分析，最后由主 Agent 对照原始材料核实并整理。记录准确片段，避免收集整段会话和无关文件。不要把模型虚构的引用当作源文。
- 项目、目标语言、相对文件路径、Key 和同键出现序号（从 1 开始）定位条目。不同源语言或分支用不同项目标识。文件移动、同键重排后应重新核对身份。
- `context` 可选，写影响判断的稳定证据。问题类别为 `translation`、`format`、`upstream`、`uncertain` 或 `style`，影响程度为 `high`、`medium` 或 `low`。建议留空时仍传空字符串。准确保存审校者标识和材料版本。
- 同位置、同类别、同理由的建议合并，保留多位审校者的来源。改写理由可能形成另一条记录，需人工识别近义项。旧的裁定不能直接套给改变后的建议。
- 版本按首次导入顺序登记。按时间顺序导入，每次素材更新或有意回退使用新版本号。对已有发现的条目重新提交原文、译文和上下文，即使没有新建议也传 `findings: []`。证据变化会标记旧发现待复核。未提交的条目不会自动刷新，删除和移动也不会被自动发现。
- 台账仅记录传入的发现及证据，不等于全项目扫描记录。将样本范围、未核验内容和发布建议随报告交付。使用报告时核对当前版本，尤其是部分导入后的旧记录。
