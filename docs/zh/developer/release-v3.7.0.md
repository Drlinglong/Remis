# Remis v3.7.0 Agent Preview 1

准备日期：2026-12-16

## 中文

### 主要更新

- 结构化翻译请求改用短编号，省去重复的原文和多余空格。一次 Grom 简中对照中，24 条文本的估算费用下降了 45.6%。普通翻译原本就使用短序号，实际节省取决于所用流程和文本。
- 校对《维多利亚 3》时，可以填入示例值试读变量，使用本机游戏资源预览部分界面。示例不会写进译文，预览效果以游戏为准。
- 支持导入《深空当铺》的本地化资源。《火星求生》可读取新版语言包，使用 Agent 时也可以制作独立的游戏语言包。
- 可以按任务导出翻译诊断。诊断记录保存在本机，任务结束后默认保留 30 天。分享前请检查原文、译文和提示词。

### 安装与反馈

下载 Windows x64 安装程序，启动 **Remis Agent Preview**。预览版与正式版分开保存项目和设置。请用项目副本试用，选择外部文件夹时仍要避免覆盖正式项目。遇到漏译、错位或旧任务无法恢复，请在 [Issues](https://github.com/Drlinglong/Remis/issues) 提供游戏、重现步骤和版本号。

### 工程质量与可靠性

- 新请求会在本地还原条目编号。旧任务仍能按原编号读取。仅在两份原文完全相同时去重，保留游戏键、变量和上下文。
- 安装包附 SHA-256 校验值。[火星求生独立词典](https://github.com/Drlinglong/Remis/releases/download/v3.7.0-agent-preview.1/Remis-SurvivingMars-Glossary_3.7.0-agent-preview.1.zip) 仍为资源版本 2026.10.08.1，含 1,711 条简中术语，其中 278 条含繁体译法。

## English

### Highlights

- Structured translation requests use shorter IDs and omit duplicate source text and extra spaces. In one 24-entry Grom test for Simplified Chinese, the estimated cost fell by 45.6%. Standard translation already used short numbers. Savings vary by workflow and text.
- Try sample values while proofreading Victoria 3 text and preview selected interfaces using local game files. Samples stay out of translations. Check the final layout in game.
- Import Probably Stolen localization resources and read updated Surviving Mars language archives. Agents can also prepare standalone game language packs for Surviving Mars.
- Export diagnostics for individual translation jobs. By default, local diagnostic records expire 30 days after the job ends. Review source text, translations and prompts before sharing.

### Installation and feedback

Run the Windows x64 installer and launch **Remis Agent Preview**. It stores projects and settings separately from stable. Test with copies and take care when selecting external output folders. Please report missing or misplaced translations and recovery issues on [GitHub](https://github.com/Drlinglong/Remis/issues) with the game, steps and version number.

### Engineering quality and reliability

- Remis restores original IDs locally and can still read older jobs. It removes only exact duplicates and preserves game keys, variables and context.
- SHA-256 checksums are included. The [Surviving Mars glossary](https://github.com/Drlinglong/Remis/releases/download/v3.7.0-agent-preview.1/Remis-SurvivingMars-Glossary_3.7.0-agent-preview.1.zip) remains at resource version 2026.10.08.1 with 1,711 Simplified Chinese terms, including 278 Traditional Chinese equivalents.
