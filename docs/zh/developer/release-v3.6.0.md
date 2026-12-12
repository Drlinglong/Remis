# Remis v3.6.0

发布日期：2026-12-12

## 中文

### 主要更新

- **用自己的电脑翻译 Mod。** Remis 现在支持 Basalt 和 Strata。这两款推理引擎专门为在本机运行 AI 模型做了优化。如果你的显卡受其中一款支持，特别推荐用它来翻译：在 Remis 里选好本机模型就能开始。
- **云端翻译有更多模型可选。** 现在可以直接选用新版 GPT、Claude、Gemini 等模型。
- **更新大型 Mod 更省心。** 增量翻译时，不同目录里的同名文件会各自保留。某个文件写入失败，其他文件也能照常完成。

### 工程质量与可靠性

- 增量翻译中，不同文件夹里的同名文件不再互相覆盖译文。
- 增量翻译中，单个普通文件写入失败时，其他文件继续生成；失败文件会列入任务警告，译文保留在归档中，下次运行时重新生成。内嵌工坊修复失败也会列入任务警告。
- 首次翻译的最终格式校验不再决定任务成败。输出文件格式不对、读不出来或校验器出错时，会报“格式校验失败”并把结果交给校对，译文照常交付；只有没有生成任何输出文件时，任务才判为失败。
- 应用重启后，未完成的词典合并、词典健康检查、Model Arena 和工坊扫描任务会标记为已中断并给出重试指引。Model Arena 保留已完成选手的结果。
- 校对页按文件分别保留草稿；保存进行中不会重复提交，切换文件时不会把结果写到另一个文件。
- 数据库迁移在提交前完成外键检查；项目与项目追踪读写配置的数据库。
- API 设置在测试连接期间修改其他字段时，仍会保留读取到的本地模型。
- 补齐校对草稿保存失败的多语言提示，清理语言文件中的重复键。
- 更新桌面端 react-router，并修补前端测试依赖。

## English

### Highlights

- **Translate mods on your own PC.** Remis now supports Basalt and Strata, two inference engines optimized for running AI models locally. If your graphics card is supported by either engine, we especially recommend trying it for translation. Select the model you’ve loaded and start translating in Remis.
- **More choices for cloud translation.** You can now select newer GPT, Claude and Gemini models directly in Remis.
- **Smoother updates for large mods.** Incremental translation keeps files with the same name in separate folders. If one file can’t be saved, the others still finish.

### Engineering quality and reliability

- Incremental updates no longer let files with the same name in different folders overwrite each other's translations.
- When one ordinary file cannot be written during an incremental update, the other files are still produced. The failed file is listed as a task warning, and its translations stay in the archive so the next run rebuilds it. Embedded workshop failures are also reported as task warnings.
- Final format validation no longer decides whether an initial translation succeeds. Malformed or unreadable output files, or a validator fault, are reported as a format validation failure and passed to proofreading, while the translation is still delivered. The task fails only when no output files were produced.
- After a restart, unfinished glossary merges, glossary health checks, Model Arena runs and workshop scans are marked as interrupted with retry guidance. Model Arena keeps completed contestants.
- Proofreading keeps drafts per file, ignores repeated save requests while a save is in progress, and never applies a save to a different file.
- Database migrations check foreign keys before committing, and project storage uses the configured database.
- Discovered local models are kept when other API Settings fields change during a connection test.
- Added the missing translations for the proofreading draft storage message and removed duplicate locale keys.
- Updated the desktop react-router and patched a frontend test dependency.
