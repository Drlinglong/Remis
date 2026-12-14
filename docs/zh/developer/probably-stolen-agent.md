# Probably Stolen Agent 支持

当前入口：[加载原理与补丁选择](probably-stolen-runtime-and-patch-selection.md)、
[Agent 操作参考](../../../.agents/skills/remis-agent/references/probably-stolen.md)、
[具体版本验收](probably-stolen-validation-20261031.md)。本页维护实现边界；后面的有日期记录描述当时状态。
代码在开发分支上演进，不能把已发布的 v3.4.0 与本分支能力混为一谈。

初始实现以 `origin/main` 的 `7f29b7c2` 为基线。原生 `Localization/<locale>.csv`
接入 Remis 的项目、初次翻译、增量更新、验证和校对链路。优先导出**独立翻译 Mod**，
玩家将它与原 Mod 一起启用。不会修改 Workshop 缓存或复制原作者 DLL、图片等素材。

独立 Mod 包含 Remis 自编的 `Remis.ProbablyStolen.Translation.dll`、翻译 CSV 和
`manifest.xml`，原 Mod ID 写入 `Prerequisites`。DLL 通过公开的 `LoadedMod.Localization`
及 `ModHook.OnModAssetsLoaded`/`OnGameLoadedInit`，向已启用原 Mod 的内存语言表加入译文。
停用时恢复自己写入的值；保留随后由其他 Mod 改动的值。重叠的 Remis 翻译包报告冲突并跳过。
建议每个原 Mod、每种目标语言只启用一个翻译包，启停后重启游戏。

没有全量复制交付。经明确批准，可通过专用安装 API 将导出包安装为新的独立 Mod；不隐式覆盖已有目录。若原生覆盖无法成立，先报告具体缺口；不能静默切换成完整 Mod 副本。

## 能力边界

- CSV 无表头，以首个逗号分隔键和值，UTF-8，可双引号包围并双写内部引号，换行使用字面 `\n`。
  重复键、损坏行、空表会阻止执行。语义 token 在模型输入中保留，写出和导出时再次验证。
- 官方语言仅 en、zh-CN、fr、de、es、ja、pl、ru，`zh-CN` 对应游戏 `zh`，西班牙语为西班牙地区。
  依据用户于 2026-10-30 提供的 Steam 支持列表记录在游戏属性。内部 it/ko/ptBR 槽不代表官方支持，不纳入任务。
- 原生检查统计 CSV；额外的 managed 检查静态解析 DLL 内嵌 JSON 和 IL 字符串，
  不加载或执行社区程序集。明确的 JSON 文本字段列为推荐候选；IL 字符串和未知字段待复核，
  已知 ID、路径等结构字段排除。单词形式的按钮文字也保留为候选。
- DLL 路径生成独立 `Remis.ProbablyStolen.Managed.dll`、`remis-bindings.json` 与译文 CSV。
  原 DLL SHA-256、程序集 MVID、方法 token/字符串序号、JSON 指针及原文绑定到条目。
  通过 Harmony 改写选定方法的 `ldstr`，以及原 Mod 中资源读取方法的
  `Assembly.GetManifestResourceStream(string)` 调用；不全局替换游戏字符串或重写原 DLL。
- 初始化时已缓存的 JSON 文本可选择明确的静态字段根，遍历受限对象图，只修改字段名和原文匹配的值。
  读取静态字段可能初始化类型，因此必须复核；默认不选择。停用恢复自己的修改，保留后续其他修改。
  缓存刷新不跟随每次语言切换，切换语言后建议重启。缓存副本、只读字段和未选根仍可能遗漏。
- 泛型方法、静态构造器跳过并记录警告；原生 DLL、IL2CPP、自定义序列化、`.resources`、
  XML/TXT/CSV 内嵌资源及动态生成文本尚无通用运行时支持。图片等非文本资源只计数。
  DLL 扫描、选定条目准备和游戏内生效是不同阶段，不能把其中任一步称为全 Mod 翻译完成。
- CyberElectronics 的 `translations.json` 是第三方英语补丁入口，不是游戏通用接口。
  本次复核发现它按内嵌字典、EnglishTranslationMod 外部字典、指定目录或默认 CyberElectronics
  外部字典的顺序合并；运行根来自 UserData 父目录，作者原补丁仅在英语 locale 激活。
  外部用户字典路径应按实际安装核对；此入口不是通用多语言接口。
  `author_catalog: true` 的专用配置可从该作者内嵌词典取中文键作源文，保留英语值用于原件校验；
  独立 managed 补丁替换资源读取结果，启用和语言切换时重新加载作者词典，停用时恢复。
  在 `TranslateText`、`Translate`、`TranslateFormatted` 三个已绑定入口的 IL 中扩展原语言条件，
  避免短 getter 内联导致切换失效。只在原 Mod 和独立包启用、当前语言有非空译文表且词典已刷新时放行；
  原 getter、原生英语与无译文语言的回退保持不变。不重编译或重打包第三方 DLL。
- 独立桥接针对安装版 Build 26284217 编译并通过官方扫描器；2026-10-31 用户已确认
  CyberElectronics 1.4.140 的日语、法语人名、文本及 UI。其他版本、语言与 Mod 的验收范围不能据此外推。
  managed 补丁声明 `files`、`reflection-external`、`dynamic-code`，玩家需接受游戏原有能力提示。
  游戏拒绝加载时不得绕过扫描器。

## Agent / MCP 流程

服务仅监听 `127.0.0.1`。开发环境从本 worktree 根运行
`scripts\developer_tools\windows\run-dev.bat --backend-only`。
先调用 `/api/agent/preflight`，核对 Release 状态，再读 `/api/agent/capabilities`。

1. `POST /api/agent/projects/inspect`：`folder_path` 指向单个 Mod 的 manifest 根，
   `game_id: "probably_stolen"`，明确 `source_language`。读取覆盖计数及 diagnostics。
2. `POST /api/agent/projects/plan`：同上，加 `name`、`import_mode: "copy"`，可带 `game_version`。
   此副本仅用于 Remis 管理，不是全量复制交付。审阅后在既有准备授权范围内
   `POST /api/agent/projects`，传 `plan_id`、`approved: true`。
3. `/api/agent/jobs/plan` 和 `/api/agent/jobs` 复用普通流程。明确 provider/model、目标语言、
   `translation_context_mode`。`dry_run: true` 不调用模型；初次 dry-run 只检查准备度。
   付费执行及模型修复需要相应范围的明确批准。
4. 轮询 `/api/agent/jobs/{job_id}`；读取 `/validation` 和 `/export-preview`。
   dry-run 没有译文，所以验证 `available: false` 不是“译文零错误”。
5. `POST /api/agent/probably-stolen/export/plan`：传 `job_id`，必要时指定
   `output_folder_name`、`target_language`（如 `zh-CN`）。预览返回独立 Mod ID、原 Mod ID、
   package_files、桥接 DLL 哈希及内容指纹。用 `target_languages` 明确选择多个语言，可合成一个独立 Mod。
   译文分属同一项目的多次任务时，可传 `translation_file_ids`，明确选择已登记且状态为
   `done` 的译文文件，并用 `target_languages` 核对语言集合。此时不能同时指定
   `output_folder_name` 或 `target_language`。仍须提供该项目的已完成 `job_id`；
   服务会检查受管目录、文件归属、完整性、原 Mod 与源文绑定，并在批准导出时重新核对登记和指纹。
   原 Mod 更新而原文未变时，先按新扫描结果复核并准备源项目，再传
   `source_binding_project_id` 刷新导出绑定。只有源 Mod、目录配置、全部条目 ID 和原文
   完全相同时才允许复用旧译文；新绑定纳入导出指纹，不修改旧成果或禁用 DLL 哈希校验。
6. 获得导出批准后 `POST /api/agent/probably-stolen/export`：`plan_id`、`approved: true`。
   重新检查条目、token、待复核标志、路径和指纹，写入新的 ZIP，记录事件与 SHA-256。
   不覆盖已有文件、不部署、不上传。把 ZIP 内的独立文件夹放入游戏 Mods 并同时启用原 Mod。
7. 已获本地安装授权时，调用 `/api/agent/probably-stolen/install/plan`，传 `export_path`、`mods_directory`；
   再调用 `/install`，传 `plan_id`、`approved: true`。安装检查导出哈希、目标不存在和文件写入一致性，
   不修改原 Mod。安装成功不代表游戏内验收完成。
   更新已安装的同一独立语言包时，须有替换授权并显式传 `replace_existing: true`。
   服务核对现有包的 Mod ID、来源、声明文件集合和运行时哈希，把整个文件树指纹纳入计划；
   批准执行时再次核对。新包先在 Mods 外暂存并验证，再替换目录；旧目录保留在游戏根的
   `.remis-language-updates/<run>/previous`，替换失败时恢复。额外文件、链接或计划后的修改会阻断。

### 增量来源与旧基线

准备新版本的隔离源项目后，对原翻译项目调用 `/incremental-preview`，传该项目的
`custom_source_path`。采用同一指纹创建 `workflow: "incremental"` 计划；复用未改文本，
只提交脏条目。若旧归档尚未关联项目 ID，可先批准调用
`POST /api/agent/projects/{project_id}/baseline/associate`（`approved: true`）。
它调用产品归档检查服务，只有项目 ID 已关联或存在完全同名的归档时才继续，禁止模糊匹配和冲突重绑。

成功的 Probably Stolen 增量更新会同步原受管项目中的 `Localization`、`manifest.xml` 和
`.remis-managed-bindings.json`，保留项目侧配置及译文路径。它不复制原 DLL，也不改变 Workshop 原件。
若翻译已归档而后续来源更新失败，修复原因后重新预览；已归档的同文译文应显示零模型提交，
不可伪造任务状态或把失败任务直接标记完成。

MCP 继续使用 `python -m scripts.mcp_adapter.server`。新增工具：
`remis_inspect_mod`、`remis_plan_project`、`remis_create_project`、`remis_job_artifacts`、
`remis_plan_native_overlay_export`、`remis_export_native_overlay`。
工具名中的 overlay 指运行时语言表覆盖，导出物是独立 Mod。
这些工具均先调用预检，执行工具的 `approved` 默认为 false；没有任意 HTTP 代理工具。

### DLL 文本准备

无 CSV 或有 DLL 覆盖缺口时，在普通翻译流程前执行：

1. `POST /api/agent/probably-stolen/managed/inspect`，传单个原 Mod 的 `folder_path`。
   返回持久化 `scan_id`、分类计数、诊断和首批候选。
2. `GET /api/agent/probably-stolen/managed/inspections/{scan_id}`，用 `offset`/`limit` 分页，
   可按 `assembly`、`status` 筛选。`view` 可选 `entries`、`static_roots`、`resource_readers`。
   推荐字段仍需确认来源语言和上下文。IL 原文不能仅凭“看起来是汉字”自动全选。
3. `POST /api/agent/probably-stolen/managed/prepare/plan`，传 `scan_id`、`name`、
   `source_language`、明确的 `selected_entry_ids`，以及可选
   `static_roots: [{assembly: "Example.dll", field_token: 67108865}]`。
4. 审阅计划后，在用户已有项目准备授权范围内向 `/managed/prepare` 提交 `plan_id`、`approved: true`。
   再核对原件哈希，生成隔离的文本来源并通过项目管理器导入；没有付费调用、原件覆盖或部署。
5. 对返回的项目使用普通翻译、验证和批准导出流程。绑定文件随任务输出保存来源哈希；
   被改动或与翻译条目不一致时禁止导出。原 Mod 更新后需要重新扫描、选择和验证，不能只替换哈希。

对应 MCP 工具为 `remis_inspect_managed_mod`、`remis_managed_candidates`、
`remis_plan_managed_project`、`remis_prepare_managed_project`。
CSV 是 Remis 内部工作表和译文运输格式，已经不再是原 Mod 必须提供的输入格式。

自然语言示例：“检查这个 Probably Stolen Workshop Mod，说明原生文本和 DLL 文本的覆盖缺口；
若可准备就创建隔离项目。先 dry-run，之后按我指定的模型翻译。导出可与原 Mod 一起启用的独立汉化 Mod。”
不要从这类请求推断未指定模型/费用范围或安装、覆盖、上传授权。

## 本地验证记录（2026-10-29，悉尼）

- 预检成功，最新官方 Release 为 v3.4.0；开发基线包含其后的主线依赖更新。
- 真实 RemisFirstVisit：识别 1 个 CSV、8 条中文源文本，隔离导入项目
  `23df6806-8c88-4908-959e-d9997399488d`。
- 初次 dry-run `job_bee0ae6fb69e446c85fe051ba51f00de` 持久化 completed，
  `allowed_actions: [create_translation_plan]`，未调用模型、无翻译产物。
- Workshop 3828902092 和 3829060860：原生资源计数为 0，分别保留 DLL 和第三方入口诊断。
  这不是“无文本”结论。
- 桥接对两种资产加载顺序、恢复旧值、取消订阅、冲突、后续第三方改动、缺失/停用原 Mod
  的离线行为测试通过。安装版 ModScanner：`Refused=False`、11 个方法、能力列表为空、HardFlags=0。
- 私有 API 原始回执：`outputs/probably-stolen/agent-dry-run-20261029/`；
  编译/扫描证据：`outputs/probably-stolen/companion-20261029/`。
- 最终聚焦回归：281 passed、4 skipped（可选外部样本/平台用例），涵盖 Agent、MCP、初次文件链路、完整增量流程、导出治理及打包配置；Python compileall、架构检查、git diff --check 通过。
- 未做真实模型翻译、实际导出用户译文、安装、游戏内验收、完整安装包构建或远端发布。

维护边界：格式适配、发现诊断、导出验证、运行时打包、HTTP 路由和 MCP 工具分开。
本次没有增加 React 状态、effect 或组件行为；GUI 专用体验延后。
新增运行时源码位于 `tools/probably_stolen_companion/`，构建收据及 Remis 自有 DLL
位于 `data/probably_stolen_companion/`，打包流程明确收集它们。未分发游戏参考程序集或第三方素材。

## DLL 适配验证记录（2026-10-30，悉尼）

- CyberElectronics Workshop 3828902092 的 5 个声明 DLL 静态扫描得到 27,094 个候选位置：
  1,030 个推荐 JSON 文本字段、22,907 个待复核项、3,157 个结构/空值等排除项。
  这些是位置计数，不是独立句子数，也不是确认的全部玩家可见文字数。
- 已通过 Agent API 把 1,030 条中文源文本准备到项目
  `6f7bf85f-7e4a-40cc-a315-75722e253589`，未选择静态字段根。
  dry-run `job_6bebbf99881744aa9668045dceb24c82` 持久化 completed；没有调用模型或生成译文。
  原 DLL 哈希复核一致，准备后的项目无原 DLL。
- 自有 Fixture 的 17 项运行时行为检查通过：真实 Harmony 补丁、指定 IL 位置、未选同文方法不变、
  JSON 资源替换且 ID 不变、缓存对象处理、语言回退、停用恢复、保留后来修改、原 DLL 更新阻断。
  测试使用 .NET Framework 宿主和上游 Newtonsoft.Json 13.0.3 net45；游戏自带 Newtonsoft
  在该宿主被强名称验证拒绝，且游戏 Harmony 不适用于 .NET 8。未绕过验证或修改游戏库。
  发布运行时仍使用安装版游戏参考程序集编译；测试宿主不是 Unity 游戏内验收。
- 最终自有 DLL 通过安装版 ModScanner：`Refused=False`、81 个方法、`HardFlags=0`，
  能力为 `dynamic-code,files,reflection-external`。辅助扫描程序遇到能力会返回 1，
  因此按官方扫描结果字段判定，不能把这个退出码当成游戏拒绝。
- 聚焦回归 221 passed、4 skipped；覆盖 Agent/MCP、静态扫描、准备批准、来源变化阻断、
  导出隔离、绑定篡改、原有适配器、增量流程及打包配置。跳过的是可选外部样本/平台用例。
  架构检查、compileall 通过。没有增加前端组件、状态或 effect。
- 私有回执在 `outputs/probably-stolen/managed-20261030/`。没有实际用户译文导出、
  Mod 安装、付费翻译、游戏内验收或远端发布；目前不宣称支持所有社区 Mod。

构建运行时使用 `build-managed.ps1 -GameRoot <安装根> -Compiler <csc.exe>`。
复现实验使用 `tools/probably_stolen_companion/tests/run-managed.ps1`，传入同样的
`GameRoot`、`Compiler`，以及 `Python`、上游 net45 `NewtonsoftPath`、新的 `OutputDirectory`。
该脚本只编译自有 Fixture，不执行社区 DLL；测试依赖仅复制到诊断目录，不打包分发。

## 短文本批处理策略（2026-10-30）

仅 `probably_stolen` 使用独立批处理策略，其他游戏继续原流程。默认每批最多 60 条，
序列化源文本预算 1,000 estimated tokens，完整输入（含 system 和输出 schema）预算
4,000 estimated tokens；这些是上限，不是每批固定用量。预算采用确定性的保守字符估算，
不是供应商计费 token 数。OpenAI 的本流程不发送人为输出上限（包括自定义参数中的
`max_tokens`、`max_completion_tokens`、`max_output_tokens`）；模型自身限制仍然存在。

紧凑指令保留完整源文本、语义标记、自定义上下文与匹配术语，合并重复的术语说明。
输入超限先拆批，单条超限明确阻断，不截断源文。响应解析、数量、标记或截断错误最多
二分三层；临时传输失败只重试一次，认证等致命错误和拒绝响应不展开请求树。
取消会在子批及重试之间检查。

任务输出目录中的 `probably-stolen-batch-diagnostics/` 记录失败类别、数量、耗时、
finish reason 和可用 usage；失败原始响应最多保留 16,384 字符，不保存密钥或请求头。
成功子批与拆分决策持久化，兼容恢复时不重复提交已成功子批。
批策略版本进入恢复配置，旧 40 条策略检查点不能直接套入新批次边界；旧数据保留，
复用需要单独实现并验证迁移。离线和模拟响应测试不代表真实模型质量或游戏内验收。

## 独立文本语法 v2

规则统一定义在 `scripts/core/game_adapters/probably_stolen_syntax.py`，模型响应、
原生 CSV 写出、后处理与导出均调用适配器的同一套校验；批量和单条提示词复用相同说明。
不继承 Paradox 或 Project Zomboid 的文本语法。

- `[...]` 是当前已检查文本中的显示括号：`[拒付租金]`、`[文档]` 的文字需要翻译。
  保留括号顺序，独立提取其中的 `{0}` 等参数，不能把整段当成不可译标记。
- 花括号参数（包括编号、格式规格和保守保留的命名参数）与转义花括号按出现次数校验；
  参数可以随译文语序移动，但不能丢失、增添或改变身份。
- 富文本标签的顺序、名称、属性保持一致，标签之间的自然语言可译。
  不把 `数量 < 5` 一类比较符误判为标签；未知形似标签的扩展仍保守保留。
- 字面 `\n` 数量保持一致，CSV 值不得出现物理换行。键、首逗号分隔和引号编码由 CSV 适配器处理。
- `$...$`、`#...#!`、`@...!` 不自动赋予 Paradox 变量、颜色或图标语义。
  第三方 Mod 若定义自有语法，需要来源证据与单独适配，不能宣称所有未知语法均已支持。

语法版本进入检查点身份，本轮批策略升级 v3；旧无 ID 策略缓存与检查点不直接复用。
60 条/1,000 tokens 是待真实模型验证的保守设置，并不保证解决错位、漏句或高推理预算耗尽。

## 条目对应与完整性 v3

每个文件的模型输入采用稳定位置 ID `e0`、`e1` 等，拆批不改变 ID。输出为
`{"translations":[{"id":"e0","text":"译文"}]}`，严格校验 ID 集合、重复、遗漏及类型，
再恢复源顺序。只有深空当铺请求上下文启用此契约，其他游戏保留原输出格式。
批次响应通过语法校验后，还会筛查空译文、非中日目标的汉字残留、数值遗漏、
长中文描述异常短译文及多句原文疑似缺句。疑点阻止该条目进入成功缓存与归档；
这是保守筛查，不等同语义判错或质量认证。当前逐条重试行为见下文。

小样本验收是开发内部步骤，不增加普通用户设置或试跑界面。2026-10-30 内部固定 54 条
德语样本在 OpenAI gpt-6-luna/high 下使用两次请求完成，实际输入 2,401、输出 2,948
（含推理 1,334）tokens，零重试与截断。复核未发现上轮样本错位或漏句复现，
但跨批的信用点、证书名称仍有措辞不一致；不能外推为全量翻译质量已认证。

## 官方与 Mod 词典边界

官方精选词典最初只有 851 条名称，遗漏了 Mechanic/mech_credits 的货币词条。
补充后为 852 条：信用点/ Credits 来自已核对哈希的官方字符串表，不能混同
MainMenu/credit 的制作人员名单。CyberElectronics 自创的初级、高级维修证书使用
独立 Mod 词典，绑定到项目后由现有翻译资源策略自动加载，不加入官方词典。

仅对显式复核为固定译名的词条，remarks 中可记录 `literal_targets`（目标语言到
允许形式的列表）。深空当铺在提示词中明确要求，并在接受输出前校验；不匹配则
记录条目级 `terminology_review`，不保存该条目的成功缓存。普通词条及模糊匹配仍按语境处理，
不能把所有语言的变格、变位都当成错误。策略 v4 隔离旧检查点。
Agent 可用批准后的 `PUT /api/agent/projects/{project_id}/glossary` 绑定已有词典，
复用现有项目绑定服务，不新增用户设置界面。

## 自动保留合格条目与失败重试

深空当铺批次按 ID 逐条验收，合格项立即以原子文件写入保存。缺失或重复 ID、空译文、
语法、完整性或固定术语失败只影响对应条目；未知 ID 不用于源文映射。无法解析的响应、
截断或拒绝仍不接受其中的内容。失败的连续条目组成重试子批，保持原 ID 和源顺序，
沿用既有三层拆批上限，单条最多两次请求，避免无限花费。

兼容的取消恢复或失败重试自动复用合格项；缓存身份包含源文、完整提示词、模型和推理参数，
策略仍为 v4，已有合格的整批缓存继续有效。原文或提示词改变不能盲用旧结果。
诊断记录包含 accepted_count、failed_count 和逐条问题，不新增用户操作或设置。

Agent API 和任务助手保留 cancelling 状态并继续轮询；界面优先显示正在取消，
不再显示旧翻译阶段。重启后失去运行进程的取消中任务显示 interrupted，
已有 partial_failed 终态则保持不变。
