# Remis 离线效率审计

在仓库根目录运行。无需启动 Remis，无需密钥。仅读取指定的本机诊断记录。不会向供应商发请求、清理诊断目录或覆盖旧报告。

```powershell
$profileDir = Join-Path $env:APPDATA 'RemisModFactoryDev'
$records = Join-Path $profileDir 'translation_diagnostics'
python -B -X utf8 -m scripts.developer_tools.efficiency --root $records --output .runtime/efficiency/run-01
```

以上命令只需 Python 3.10+ 标准库。完整分析可选用开发机已有的 tiktoken 0.13.0 和 o200k_base 词表。工具会在初始化前校验本地词表并禁用缓存缺失时的下载。不会将分词器加入产品依赖。

```powershell
python -B -X utf8 -m scripts.developer_tools.efficiency --root $records `
  --token-cache "$env:USERPROFILE/AppData/Local/Temp/data-gym-cache" `
  --task 4d26454a-5d89-438a-b7e7-89db112b8990 `
  --task 54ccd911-b141-4a8d-a96d-148b42f06ea7 `
  --repair-db "$profileDir/remis.sqlite" --repair-job 5e68f1f7-9c81-48dd-a9dd-78286ba069d0 `
  --output .runtime/efficiency/anz-01
```

省略全部 `--task` 会扫描整个目录。使用重复的 `--task` 指定一组任务。独立修复任务必须显式指定数据库与任务 ID。请使用静止的本地数据库或快照，工具以只读 immutable 模式打开，检测到未清空的 WAL 会拒绝读取。只查询修复所需字段。不要将输出放到受管项目或诊断目录。

## 读报告

- `baseline.md` 给出汇总，`tasks.csv` 支持逐任务对比，`baseline.json` 提供各阶段明细、回执字段覆盖数、诊断文件大小与 SHA-256。报告包含本地任务标识、模型名及语料指纹，建议保存在 Git 忽略的私有目录。不会导出原文、译文、提示或响应。
- 按任务内 request_id 连接 events、payloads、usage，同一流内重复 ID 只取首次并标记。不同流的同一请求只计一次。首轮包含后来重试的首次消耗。额外尝试、无批次调用、失败任务分别报告。无批次用途仅按已知提示开头识别，其他归入未分类。独立修复只统计工作流记录，不能作计费回执。
- 仅完整的 completed 任务纳入每千行指标。分母是 entries_written 中 origin=model 的行数，归档、源文回退、内嵌修复写回不增加分母。分子包含该任务全部可核请求。秒数取各任务时长之和，不能当成并发任务的日历跨度。批级延迟为 events 的 elapsed_seconds，P95 取向上取整序位。输入输出按回执原值合计，推理和缓存字段另列。
- 可选分词仅拆解首轮请求，分区按消息中的显式分隔符识别。分段与整条消息独立编码，边界差异和供应商封装会造成差额。模糊候选统计和重复原文仅供筛查，未判定可以删除。停用词检测只适用于英文，检查 ASCII 术语与同批解码后原文的完整词交集。
- 退出码 0 表示审计完成，即使包含历史失败任务。1 表示跳过任务或发现证据缺口，仍可查看报告。2 表示输入或输出条件不满足。无记录的 CPU、IO、重试因果收益等不推算。存档字节数不能视为累计写入量。
- 复测时按 corpus_sha256、目标语言、模型、游戏和工作流匹配样本，先核对结果与源文回退，再比较每千行、首轮、重试与任务总量。语料指纹取每条 batch_result 原文 UTF-8 的 SHA-256，排序后合并再哈希，保留重复次数，忽略顺序与批次边界。它不证明键、文件或设置完全等同。历史诊断会被 Remis 按保留策略清理，聚合报告可留作对照，但无法从聚合值重建原文。

新版普通词典段按条件和建议计数。仅旧版显示匹配类型和置信度，跨版比较请使用总候选数和分段 token。深空当铺的紧凑 JSON 未按普通词典段拆分。

## 验证

```powershell
python -B -m pytest -q tests/test_efficiency_records.py tests/test_efficiency_prompts.py tests/test_efficiency_repairs.py
```
