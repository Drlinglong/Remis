# 云模型目录与本地推理兼容性（2026-12-11）

目录按 Remis 实际调用的平台核对。模型页存在不代表托管 API 仍对外提供同一 ID。
未运行付费生成请求；实际配额和账号权限由各平台决定。

- 直连新增 GPT-6.2 Sol／Astra、GPT-6.1 Terra、Claude Fable 5.2、Gemini 4 Hydrogen／Neon／Carbon、两款 Gemini Flash-Lite、Qwen4、Kimi K3.1、MiniMax M4／M3.1、GLM 5.4 和 Muse 等。已明确请求格式和可用档位的项才启用内置预设；其余不代填参数。
- OpenRouter 用公开 models 响应核对 13 个新增 ID，保留已保存的旧 ID 与原有推理映射。旧 `qwen/qwen3.8-max` 不在公开目录，新增可手动选择的 `qwen/qwen3.8-max-0902`；应用不会悄悄替换旧项目中的模型。
- ModelScope 公开托管目录确认 `deepseek-ai/DeepSeek-V4-Pro` 和 `deepseek-ai/DeepSeek-V4.1-Flash-1017`。未将没有出现在该目录的 `deepseek-ai/DeepSeek-V4-Flash` 加进来。
- NVIDIA 公开托管目录确认 `minimaxai/minimax-m3.1-flash` 和 `moonshotai/kimi-k3.1-pro`。前者是未保存模型的默认值；仍保留旧 DeepSeek ID 供已配置项目沿用，但公开目录不再列它。需要时请在设置中手动更换。
- 保留现有 API 地址；不把 MiniMax 用户自动切到另一地区的端点。已保存的项目、密钥或客户端设定不迁移。

## 核对入口

- [OpenAI 请求约束](https://developers.openai.com/api/docs/guides/deployment-checklist)、[Claude Fable 迁移指南](https://platform.claude.com/docs/en/models/fable-5-2/migration-guide)、[Gemini 模型](https://aistudio.google.com/docs/models)与[思考档位](https://aistudio.google.com/docs/thinking)。
- [QwenCloud 模型](https://docs.qwencloud.com/developer-guides/getting-started/text-generation-models)、[Kimi K3.1](https://platform.kimi.ai/docs/guide/kimi-k3-1-pro-quickstart)、[MiniMax Chat API](https://platform.minimax.io/docs/api-reference/text-openai-api)、[智谱模型](https://docs.bigmodel.cn/cn/guide/start/model-overview)、[Meta 模型](https://dev.meta.ai/docs/models)。
- 公开目录：[OpenRouter](https://openrouter.ai/api/v1/models)、[ModelScope](https://api-inference.modelscope.cn/v1/models)、[NVIDIA](https://integrate.api.nvidia.com/v1/models)；[SiliconFlow Flash 更新](https://docs.siliconflow.cn/docs/release-notes/overview?release=model-upgrade-deepseek-v41-flash-upgraded-to-deepseek-v41-flash-1017)。
