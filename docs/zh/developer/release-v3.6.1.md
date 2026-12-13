# Remis v3.6.1

发布日期：2026-12-14

## 中文

### 主要更新

- 增量翻译时，如果常规 Paradox 本地化文件全部写入失败，任务仍会提示失败，但已经生成的译文会保存。修好输出目录后重试，重启 Remis 也能复用这些译文，不用再让模型翻译一遍。
- OpenAI 直连和 OpenRouter 新增可选的 GPT-6.3 Astra，不会替换你现有的模型设置。

### 工程质量与可靠性

- 复用 SQLite 译文归档。正常写入、部分写入失败、Shell 模式和其他游戏格式的处理方式不变。
- Windows x64 完整安装包附带 SHA-256 校验值。《火星求生》独立词典仍为资源版本 `2026.10.08.1`（1,711 条简中术语，278 条含繁体译法）：[下载词典](https://github.com/Drlinglong/Remis/releases/download/v3.6.1/Remis-SurvivingMars-Glossary_3.6.1.zip)。

## English

### Highlights

- If an incremental update cannot write any ordinary Paradox localisation files, the task still reports a failure, but Remis saves the translations it already generated. Fix the output directory and retry: Remis can reuse those translations even after a restart instead of sending them to the model again.
- GPT-6.3 Astra is now an optional model for OpenAI and OpenRouter. Your current model selection does not change.

### Engineering quality and reliability

- Reuses the existing SQLite translation archive. Successful builds, partial write failures, Shell mode and other game formats keep their existing behaviour.
- The full Windows x64 installer comes with a SHA-256 checksum. The standalone Surviving Mars glossary remains at resource version `2026.10.08.1` (1,711 Simplified Chinese terms, including 278 with Traditional Chinese translations): [Download glossary](https://github.com/Drlinglong/Remis/releases/download/v3.6.1/Remis-SurvivingMars-Glossary_3.6.1.zip).
