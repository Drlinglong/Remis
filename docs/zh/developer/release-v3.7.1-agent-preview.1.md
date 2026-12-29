# Remis v3.7.1 Agent Preview 1

准备日期：2026-12-30

## 中文

### 主要更新

- 大型项目的校对和保存减少了重复工作。普通 Paradox 文件改一条译文时，归档只同步有变化的条目。
- 在「质量与术语 → Agent 审校」中，可以复制指令给能访问本机 Remis 的外部 Agent，刷新后查看原文、译文、建议和理由，选择采纳。页面先显示首批结果，可以取消加载，重新打开时复用未变化的摘要。
- 加快术语匹配与校验，保留模糊匹配和拼写差异支持。

### 试用须知

Windows x64 用户请下载安装包。预览版默认使用独立数据目录 RemisAgentPreview 和端口 1454，会沿用已有的 Agent Preview 数据。请用独立的项目副本试用，避免两个版本操作同一份译文。使用外部 Agent 时，请确认连接的是预览实例。自定义游戏适配器需要在自己的分支集成上游改动，本安装包不含 Endless Sky 适配器。

### 工程质量与可靠性

本机 Vic3 179 文件的审校概览接口从 47.29 秒降至首次 12.66 秒，随后三次中位数 1.33 秒。逐文件比对结果一致。计时不含桌面渲染或模型调用。按批复用文件清单，写入前仍检查当前文件、归档与审校决定。无需迁移归档数据库。欢迎在 [讨论 #263](https://github.com/Drlinglong/Remis/discussions/263) 反馈实际项目规模和读写时间。

## English

### Highlights

- Proofreading and saving large projects involve less repeated work. For regular Paradox files, editing one translation updates only changed archive entries.
- Open **Quality & Terminology → Agent Review** to copy instructions for an external agent with access to your local Remis instance. Refresh to compare the source, translation, suggestion and reasoning before accepting changes. The first files appear early, loading can be cancelled, and reopening the page reuses unchanged summaries.
- Faster glossary matching and validation retain fuzzy matching and spelling variants.

### Trying the preview

Download the Windows x64 installer. Preview defaults to its own RemisAgentPreview data folder and port 1454. It reuses existing Agent Preview data. Test on a separate project copy and keep the two versions away from the same working files. Check that your agent connects to Preview. Custom game adapters need integration in your branch. The installer does not include an Endless Sky adapter.

### Engineering quality and reliability

On a local 179-file Victoria 3 project, review overview requests took 47.29 seconds before optimization, 12.66 seconds on first load and a median of 1.33 seconds over three subsequent loads. All file results matched. Timing excludes desktop rendering and model calls. File lists are reused within batches. Saving still verifies current files, archive state and review decisions. No archive migration is needed. Please share project size and timings in [Discussion #263](https://github.com/Drlinglong/Remis/discussions/263).
