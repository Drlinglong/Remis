# Remis v3.6.0

发布日期：2026-12-12

## 中文

### 主要更新

- 新增本地推理引擎 Strata 和 Basalt。在 API 设置中填写以 `/v1` 结尾的服务地址后，可直接读取服务上已加载的模型。API Key 可选；已保存的 Key 只发送到已保存的服务地址。Qwen4 和 Qwen3.8 Flash Next 系列模型提供已核对的推理档位。
- 更新云端模型目录，加入 GPT-6.2 Sol／Astra、GPT-6.1 Terra、Claude Fable 5.2、Gemini 4 系列、Kimi K3.1、MiniMax M4／M3.1、GLM 5.4 等。已保存的模型选择不变。未保存过模型的 NVIDIA 用户，默认模型改为 `minimaxai/minimax-m3.1-flash`。
- 删除仍有模组档案馆数据的项目时，会提示先到“模组档案馆”删除档案数据，不再弹出英文报错。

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

- Added the Strata and Basalt local inference engines. Enter a service address ending in `/v1` in API Settings and Remis reads the models the service has loaded. The API key is optional, and a saved key is sent only to the saved address. Qwen4 and Qwen3.8 Flash Next models offer verified reasoning levels.
- Refreshed the cloud model catalogue with GPT-6.2 Sol and Astra, GPT-6.1 Terra, Claude Fable 5.2, the Gemini 4 family, Kimi K3.1, MiniMax M4 and M3.1, GLM 5.4 and others. Saved model selections are unchanged. NVIDIA users who never saved a model now default to `minimaxai/minimax-m3.1-flash`.
- Deleting a project that still has Mod Archive data now explains that the archive data must be deleted first, instead of showing a raw error.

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
