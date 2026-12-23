# OpenRouter 结构化翻译要求

2026-10-09 起，OpenRouter 批量翻译和批量修复必须显式请求 JSON Schema，
不能只依赖提示词中的“返回 JSON”。普通初次和增量翻译采用二元数组协议，
例如 `{"translations":[[1,"译文甲"],[2,"译文乙"]]}`。批量修复保留原有的
`{"translations":["译文"]}`。两者都要求条数一致，且顶层对象只允许一个 `translations` 字段。

## 普通初译与增量翻译

普通批次按实际发送的原文从 1 重新编号。只读上下文不占编号。模型可以打乱返回顺序，
本地按编号恢复原顺序，然后沿用现有的引号、换行规范化和文件索引映射。
编号与原文同时传输，游戏变量、格式和语义标记完整保留。

二元数组仍要求模型返回整数编号和字符串译文。本地也接受无前导零的 ASCII 正整数字符串，
例如 `"1"`。统一为整数后再检查重复、缺失和越界，`1` 和 `"1"` 视为同一编号。
布尔值、浮点数、符号、空格和全角数字均不接受。非空原文收到空白译文也会触发重试。
编号出错时拒绝本次响应，
不按位置猜测译文归属。合法编号仍可能配上错误译文，后续格式检查和语义审校仍然必要。

普通批次在收到响应后检查连续重复。译文中含字母或数字的片段（含汉字，最长 96 个字符）
连续出现至少 6 次且覆盖至少 48 个字符，或连续空白达到 4096 个字符时，检查原文是否
已有同类重复。游戏解析器识别出的同一方括号或美元变量出现至少 6 次、比原文多至少
5 次且达到原文次数的 4 倍时，也视为循环。新增的循环触发重试，诊断码为
`repeated_output`。不同条目可有相同译文。
检测不会截短译文，也无法中断供应商已执行的生成。

普通翻译批次在仍有重试机会时，遇到输出校验失败或可重试的上下文超限，
至少 8 条就按原顺序对半拆分，最多拆两层（例如 96 → 48 → 24）。
若前半批需要再拆，后半批直接沿用更小的分组。下一原始批次仍采用正常预算。
每个子批从 1 重新编号，独立限速和校验。小批或到达深度上限后按原大小重试。
限流和网络故障沿用原有退避，供应商判定为致命的错误直接上报。
拆分可能增加请求数。所有子批成功后才按父批记录进度和断点。
任一子批耗尽重试就停止处理剩余子批，整个父批回退原文，不写成功断点。

原生 Schema 要求完整对象。仅使用提示词的接口也接受完整二元数组列表和单层 Markdown
代码围栏，随后执行相同的编号检查。自定义格式提示会保留，运行时的输出协议优先。
已完成的断点沿用原有译文列表，编号只存在于本次请求中。Probably Stolen、Agent 原生
Batch、翻译试验和 Model Arena 保留各自的输出协议。

## OpenRouter 请求与验证

`BaseApiHandler._call_batch_api` 为批次提供独立的输出契约入口；其他供应商
继续使用各自适配器。OpenRouter 覆盖该入口，请求 `strict=true`、
`require_parameters=true`、`allow_fallbacks=false`，保留已有推理设置及路由限制。
已有 `generate_structured_with_messages` 同样禁止供应商自动回退。

批量翻译先用原生 JSON、编号和条数校验，再进入既有的输出规范化流程；不依靠
JSON 修复把违反契约的输出算作成功。批量翻译不启用 response-healing。
不兼容端点应返回错误，禁止删掉 schema 后改成纯文本重发。

这不取代翻译内容的硬校验和人工复核，也不改变自由文本交互接口的返回类型。
单条自由文本接口与 Model Arena 的历史执行配方不属于本次批次契约改动。

Aventine 新评测必须把该输出契约作为新版本记录；不能覆盖历史 prompt-only
成绩，也不能把旧版的代码块格式问题解读为严格结构化输出能力的失败。

参考：https://openrouter.ai/docs/guides/features/structured-outputs

## 其他供应商的批次输出契约（2026-10-09）

同一 `translation_output_contract` 现在也覆盖以下供应商；各适配器实现
`_call_schema_batch_api`，由 `call_batch_with_contract` 统一调度并做本地信封校验：

| 供应商 | 原生请求方式 | 模式 |
| --- | --- | --- |
| OpenRouter | `response_format` json_schema，`strict=true`，禁止回退 | `strict_json_schema` |
| OpenAI | `response_format` json_schema，`strict=true` | `json_schema_with_capability_fallback` |
| Gemini | `response_mime_type=application/json` + `response_json_schema` | 同上 |
| Anthropic | `output_config.format`（json_schema；数组条数在本地校验） | 同上 |
| LM Studio / vLLM / Basalt | `response_format` json_schema | 同上 |
| Ollama（原生） | `format` 字段传入 JSON Schema | 同上 |

能力表见 `scripts/core/provider_structured_output.py`。只有当请求本身因输出格式字段被拒
（400/404/415/422/501 且错误信息提到 schema/format，或 SDK 不支持该字段）时，该 handler
才会放弃 schema 并改用提示词 JSON 重发一次，之后在本实例内对同一输出协议保持提示词模式。契约违例、
限流、超时和 5xx 绝不触发降级；OpenRouter 仍然不降级。其余供应商（DeepSeek、Grok、
Qwen、Kimi、KoboldCpp 等）继续使用提示词 JSON 加本地校验。

## 停用 `[[_QT_]]` / `[[_NL_]]` 输入遮罩

- 输入不再遮罩引号和换行。批次原文以 JSON 字符串字面量呈现（只做序列化，不做替换），
  提示词附带 `SOURCE VALUE ENCODING` 说明。永久禁止用占位符替换语义 Paradox 记号。
- 输出统一经过 `normalize_model_output`：真实换行转为字面 `\n`；仅当直引号能无歧义
  成对时才按 `QUOTE_STYLES` 套用目标语言引号，否则保持原样。
- `restore_legacy_mask_tokens` 仍兼容历史输出中的规范与畸形遮罩片段（如 `[ [_QT_]]`、
  `[_QT_]]`）。当存档的原始模型输出（检查点、Model Arena 历史、基准重放）中扫描
  `_QT_` / `_NL_` 结果为零时，即可删除该兼容层。
- 新增仅供人工复核、不阻断、不进入修复队列的机械检查：`validation_unpaired_quotes`
  与 `validation_line_break_count_mismatch`。
- 用户自定义的提示词覆盖若仍提到旧记号，不影响运行，但建议删除该句。
