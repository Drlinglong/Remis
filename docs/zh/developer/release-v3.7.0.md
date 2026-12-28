# Remis v3.7.0

准备日期：2026-12-28

## 中文

### 主要更新

- **减少输入 token，降低翻译费用。** Remis 精简了提示词，减少了重复发送的原文，并在结构化翻译中改用更短的编号。在 Grom 项目 24 条文本的简中翻译对照测试中，**估算费用降低了 45.6%**。实际节省取决于翻译方式、文本和模型计价。
- 翻译短名称时，Remis 可以一次处理更多条目。遇到长事件会自动减小批次。普通云端翻译默认每批最多 96 条，仍可手动调低。部分回复缺项、重复或被截断时，Remis 会尝试拆小批次重试。重试可能产生额外费用。
- 初次翻译会更早保存已经通过检查的批次。任务中断后，请在任务中心查看能否续译。增量翻译会核对项目与旧译文的对应关系。如果归档写入失败，Remis 会提示失败并保留已生成的文件。
- 校对《维多利亚 3》时，可填入示例值试读变量，并用本机游戏资源预览部分界面。示例不会写进译文，最终显示以游戏为准。
- 支持导入《深空当铺》的本地化资源，支持读取新版《火星求生》语言包。使用 Agent 还可为《火星求生》制作独立语言包。
- 可按任务导出翻译诊断。记录默认在本机保留至任务结束后 30 天。分享前请检查其中的原文、译文和提示词。

### 安装与兼容性

使用 Windows x64 正式版安装程序。正式版与 Agent Preview 分开保存设置和项目。升级前请备份重要项目。安装程序和[《火星求生》独立词典](https://github.com/Drlinglong/Remis/releases/download/v3.7.0/Remis-SurvivingMars-Glossary_3.7.0.zip)均提供 SHA-256 校验值。

词典资源版本 2026.12.24.1 含 1,711 条简中术语，其中 278 条附繁体译法。新增葡萄牙语（巴西）、法语、德语、波兰语、俄语、西班牙语和土耳其语七份官方用词提取表，尚未逐条人工复核。

### 工程质量与可靠性

- 按短编号核对每批的原文和译文，检查编号是否完整且唯一，检测异常重复输出。编号正确仍可能存在误译。
- 避免并发提交翻译时阻塞数据库写入，隔离各任务的进度日志，防止记录错误时反复写库。
- 调整多义词的词典提示，减少《维多利亚 3》嵌套格式误报。Anthropic 的默认输出上限提高至 32,768 tokens，保留用户自定义值。

## English

### Highlights

- **Fewer input tokens can lower translation costs.** Remis now uses shorter prompts, sends less duplicate source text and uses shorter IDs for structured translation. In a comparison translating 24 Grom entries into Simplified Chinese, **estimated costs fell by 45.6%**. Savings vary with the workflow, text and model pricing.
- Remis groups more short names together and sends fewer entries for long events. Standard cloud translation now defaults to a maximum of 96 entries per request. You can lower this limit. Remis can retry smaller groups when replies omit entries, repeat text or end early. Retries may incur additional charges.
- Initial translations save validated batches sooner. After an interruption, check Task Center for a resume option. Incremental translation checks that earlier translations belong to the project. If saving the archive fails, Remis reports the failure and keeps the generated files.
- When proofreading Victoria 3, try sample values for variables and preview selected interfaces with local game assets. Samples stay out of translations. Check the final layout in game.
- Import Probably Stolen localization resources and read newer Surviving Mars language archives. Agents can also prepare standalone language packs for Surviving Mars.
- Export diagnostics for individual translation jobs. By default, Remis keeps these records locally for 30 days after each job ends. Review source text, translations and prompts before sharing.

### Installation and compatibility

Use the Windows x64 stable installer. Stable and Agent Preview store settings and projects separately. Back up important projects before upgrading. SHA-256 checksums accompany the installer and the [standalone Surviving Mars glossary](https://github.com/Drlinglong/Remis/releases/download/v3.7.0/Remis-SurvivingMars-Glossary_3.7.0.zip).

Glossary resource 2026.12.24.1 includes 1,711 Simplified Chinese terms, 278 with Traditional Chinese equivalents. Seven new lists contain official wording extracted for Brazilian Portuguese, French, German, Polish, Russian, Spanish and Turkish. These lists still need human review.

### Engineering quality and reliability

- Remis checks that short IDs match each source entry exactly once and detects excessive repetition. These checks cannot guarantee translation accuracy.
- Concurrent translation submissions leave the database free to finish pending writes. Each job captures its own progress logs, and persistence errors no longer trigger recursive writes.
- Glossary instructions distinguish different senses of a term. Victoria 3 validation flags fewer valid nested expressions. Anthropic requests now default to a 32,768-token output limit and respect custom values.
