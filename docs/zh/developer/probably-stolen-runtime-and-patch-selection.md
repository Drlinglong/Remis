# 深空当铺的文本加载与补丁选择

本文负责解释加载机制和选择依据。操作请求字段以
[Agent 游戏操作参考](../../../.agents/skills/remis-agent/references/probably-stolen.md)为准；
[实现与覆盖契约](probably-stolen-agent.md)记录实现边界，
[2026-10-31 验收记录](probably-stolen-validation-20261031.md)记录具体版本的证据。
这些能力来自本开发分支，不能仅凭已安装程序显示 `3.4.0` 就推断它具有相同 API。

## 游戏如何得到 Mod 文本

安装版 0.46D 的 ModLoader 发现本地 `Mods/<目录>/manifest.xml` 和 Workshop 项目。
manifest 声明 Mod ID、程序集、依赖及能力；程序集中的 `IMod` 实现参与初始化、启用和停用。
随后装载纹理和原生语言资源并触发 `OnModAssetsLoaded`，游戏就绪阶段触发 `OnGameLoadedInit`。
本地包可能先于 Workshop 原件注册，不能只假设一种顺序或在 DLL 初始化时就认定语言表已存在。
运行日志中的“registered / initialized”“locale entries loaded”和“hooks installed”是不同阶段。

原生格式是根目录下的 `Localization/<locale>.csv`：UTF-8、无表头，每行第一个逗号分隔键和值，
带引号的值以双引号转义。这里不是通用任意 CSV，也不是 Paradox YAML。
当前支持的正式语言槽为 `en`、`zh`、`de`、`ja`、`ru`、`fr`、`es`、`pl`；
Remis 的源语言代码 `zh-CN` 对应文件槽 `zh`。资源或内部枚举中存在其他 locale，不等于正式支持。

表加载到每个 `LoadedMod.Localization[locale][key]`。**语言表不会自动翻译所有 C# 字符串。**
作者代码可以按当前语言查表，也可以硬编码 `Localization["zh"]`，还可以完全绕过查表：

```mermaid
flowchart LR
    Loader[ModLoader] --> Tables[LoadedMod.Localization]
    Tables --> Lookup[作者查词方法]
    DLL[作者 DLL] --> JSON[内嵌 JSON]
    DLL --> IL[C# 字符串常量]
    JSON --> Cache[初始化后的对象或缓存]
    Lookup --> UI[对白 / 人名 / 游戏内 UI]
    IL --> UI
    Cache --> UI
    Dictionary[第三方词典与语言开关] --> UI
```

安装版曾未暴露文档示例中的 `ModHelper.GetLocalized`；桥接使用已核验的语言表与当前 locale。
不要编造缺失的游戏 API。查表回退也必须核对作者实际实现；游戏推荐的 locale → English → key
惯例不能覆盖作者自定义的中文回退或字典合并规则。

## 根据真实读取路径选择补丁

| Mod 类型与证据 | 适合的交付 | 必须检查的地方 |
|---|---|---|
| 原生 CSV，代码按当前语言查表 | 通用 native 独立语言包：Remis 自有 `Translation.dll` + 目标 CSV + 依赖 manifest | 源 Mod ID；语言槽；键集合；生命周期与停用恢复 |
| CSV 存在，但方法硬编码中文表 | 为这个方法编写、审核有版本约束的专用适配器；不是仅添加目标 CSV | 方法签名与模块身份；缺失键/语言回退；原 Mod 与语言包的启停 |
| DLL 内嵌 JSON，字段被已识别的资源读取方法消费 | managed 独立语言包：哈希绑定的 JSON 路径替换 | JSON 指针、原值、资源哈希、读取方法；对象是否已缓存 |
| DLL 的 C# / IL 自然语言常量 | 逐条复核后绑定方法 token + 字符串序号，通过 managed 运行时替换 | 区分显示文本、日志和逻辑标识；同文的另一个方法不能被连带替换 |
| 初始化时已缓存的 JSON 文本 | 明确批准的静态字段根与受限对象图更新，或在初始化前装好读取钩子 | 读静态字段可能初始化类型；停用仅恢复自己仍拥有的值 |
| 作者自带英文词典/翻译补丁 | 单独审核字典源、合并顺序、语言门槛及三个查词入口；已实现的 Cyber 专用配置可用 `author_catalog: true` | 替换字典不代表查词路径已激活；外部字典可能后加载覆盖；不能推广成通用接口 |
| 原生 DLL、IL2CPP、泛型/静态构造器入口或未知序列化器 | 保留覆盖缺口，报告需要适配开发 | 不执行社区 DLL 做扫描，不关闭扫描器/哈希限制，不静默跳过失败资产 |

通用 managed 包只含 Remis 自有运行时、选定译文和绑定，不分发原 DLL 或图片。
原 Mod 仍负责玩法、资源和存档。源码副本、直接替换作者 DLL 或删除英文 DLL不是当前独立包的交付方式。
专用适配器需要开发审核，不能把任意 demo adapter 复制到别的 Mod 后改几个 ID 就宣称支持。

### 两个已验证的实例

**Remis First Visit**：原 Mod 只有中文 CSV，`RemisVisitMod.Text(string)`固定查中文表。
单纯增加七份 CSV 无法改变此方法。专用语言包在内存中拦截这个查词入口，使用自己加载的当前语言表，
缺失、空译文、中文或原 Mod 停用时回到原方法。自有适配器及可重跑测试见
[示范适配器源码](../../../examples/probably-stolen/remis-first-visit-languages/README.md)。
它是已审核的特例，不是普通导出 API 自动生成的通用桥接。

**CyberElectronics 1.4.140**：名字来自 JSON，部分对白是 IL 常量，描述还会拼接名字与 `arrivalLine`。
自带 `ProbablyStolenEnglishTranslationPatch.dll` 用内嵌字典拦截对白和 UI。
其 `ShouldTranslate` 仅允许 `en`、`en-*`、`en_*`，不能只说“非中文就启用”。
Remis 的专用配置把中文字典键作为源文，保留原英语值作原件校验；替换读取结果并按 locale 重新加载词典。
运行时在 `TranslateText`、`Translate`、`TranslateFormatted` 三个绑定入口中扩展原 getter 的调用结果，
仅在依赖与语言包启用、当前语言有非空表、词典刷新成功时启用目标语言。
不改原 getter，保留原生英语及缺失语言行为；如果入口签名或语言条件形态变化，则阻断并复核。
这也避免单独 patch 很短的 getter 后被 JIT 内联绕过的问题。

过去出现过“日语名字 + 中文对白”的真实失败：JSON 名字替换成功，作者的英文语言开关仍关闭。
对应日语译文实际已存在；重翻 CSV 不能修复这个故障。测试现已模拟仅英语开关及 getter 内联，
覆盖六语、三入口、原生英语、中文回退、停用、其他 Harmony owner 和来源变更阻断。

## 来源更新、可复用结果与验证

原 DLL 哈希或 MVID 改变，运行时会停止套用旧绑定；不能手填新哈希来解除保护。
重新静态扫描和复核后，若源 ID/文本集合与专用配置完全相同，可用新准备项目刷新导出绑定。
有新增、变化或删除时，给原翻译项目传新准备目录，先做增量预览，再以该指纹计划增量翻译。
按稳定键复用已有译文，只提交脏条目。保留未选候选，不把“已选文本覆盖”写成“全 Mod 覆盖”。

归档、检查点和请求缓存用途不同：旧基线按项目与目标语言复用；增量工作不支持任务检查点续跑。
需要新计划时，完全相同请求的合格条目仍可从受管缓存恢复，且重新校验语法、完整性和固定术语。
不能修改缓存身份、伪造 completed 状态或把中文回退当译文成功。

验证依次区分：资源解析与格式 → 导出文件/依赖/来源绑定 → 官方能力扫描 → 合成宿主运行时 → 游戏内显示。
前一层通过不代表后一层通过。安装后重启游戏，确认原 Mod 与独立包同时启用，并在实际对白、
动态描述及 UI 上检查；可用已有存档中能触发目标内容的位置，无需为了验证语言包强制开完整新局。
源码、测试入口和特定版本的游戏内验收范围见验收记录，不能外推到未测试的语言或所有社区 Mod。
