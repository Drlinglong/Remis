<div align="center">

  <img src="../website/public/assets/remis-logo.png" width="150" alt="Project Remis Logo">

  <h1>Project Remis</h1>
  <strong>P社Mod本地化工厂 (Paradox Mod Localization Factory)</strong>

  <p>
    <a href="https://github.com/Drlinglong/Remis/releases/latest"><img src="https://img.shields.io/github/v/release/Drlinglong/Remis?style=for-the-badge&logo=github&label=Release&labelColor=1a1a2e&color=4ecdc4" alt="Release Version"></a>
    <img src="https://img.shields.io/badge/Platform-Windows-blue?style=for-the-badge&logo=windows&labelColor=1a1a2e" alt="Platform">
    <img src="https://img.shields.io/github/license/Drlinglong/Remis?style=for-the-badge&label=License&labelColor=1a1a2e&color=lightgrey" alt="License">
  </p>

  <p>
    <a href="README_ZH.md"><img src="https://img.shields.io/badge/阅读文档-简体中文-blue.svg?style=flat-square"></a>
    <a href="../README.md"><img src="https://img.shields.io/badge/Read_Docs-English-green.svg?style=flat-square"></a>
    <a href="README_RU.md"><img src="https://img.shields.io/badge/Документация-Русский-red.svg?style=flat-square"></a>
  </p>

</div>

Remis 是面向游戏 Mod 的本地化桌面应用，支持翻译、术语管理、格式校验和人工校对。

## 按任务开始

- **在桌面端汉化或更新 Mod。** 导入受支持的 Mod，选好模型和词典，再翻译、检查格式和校对。Mod 更新后可复用上一版译文。[桌面工作流](#核心工作流)
- **查阅《深空当铺》术语。** 在桌面端打开 **质量与术语 → 词汇表管理 → `probably_stolen`**，可查阅和编辑内置参考词典。词典包含 851 条候选术语，每条覆盖八种语言，涉及物品和角色名称、派系与游戏机制。v3.6.1 安装包对《深空当铺》的支持限于这份词典。格式调研涵盖游戏原生 CSV、Custom Start 和 PSApi 等资源。[词典数据](../assets/release_glossaries/probably_stolen/glossary_candidate.json) · [词典管理指南](zh/user-guides/glossary.md#随-remis-安装的参考词典) · [Mod 格式与本地化调研](zh/developer/probably-stolen-adapter-research.md#四类资源与交付边界)
- **让外部 Agent 规划并跟踪汉化。** 启动 Remis，把安装提示交给 Codex 或兼容的 Agent，然后让它检查项目、展示翻译计划并核验结果。Agent 调用本机接口，由 Remis 执行并记录任务。[Agent 快速开始与示例提示](zh/developer/agent-api-quickstart.md)

## 通过外部 Agent 使用高级工作流

- **在开发版中汉化《深空当铺》Mod。** 把原 Mod 文件夹和目标语言告诉 Agent，让它检查清单和文本加载方式，再为原生 CSV 或受支持的托管文本展示导入计划。经批准，Remis 可导出与原 Mod 同时启用的独立语言包。规划前先在当前开发实例的 `/api/agent/capabilities` 查看 `probably_stolen` 条目及其 `game_support`。[独立语言包指南](zh/user-guides/probably-stolen.md) · [Agent 操作参考](../.agents/skills/remis-agent/references/probably-stolen.md)
- **提交云端 Batch，关机后继续跑。** 在 **Remis 设置 → API 设置** 配置 OpenAI 或 OpenRouter。让 Agent 核对 `batch_jobs.supported`，用冻结的术语版本和受支持的项目文件拟定计划，确认付费范围后提交。云端接受任务且 Remis 保存任务 ID 后，本机可以关机。重启 Remis 后取回并校验结果，写回另行批准。[原生 OpenAI Batch Skill](../.agents/skills/remis-native-batch/SKILL.md) · [高级 API 可用状态](zh/developer/advanced-agent-policy.md)
- **转换简繁或地区用词。** 给 Agent 提供替换规则和保护词，预览转换结果，确认后再应用。Remis 调用在线转换服务，发送文本前需要授权。[转换 Skill](../.agents/skills/remis-chinese-conversion/SKILL.md)

这两项工作流通过本机 **Agent API** 操作，目前没有桌面入口。桌面端内置的 **Remis Copilot** 提供产品帮助，并可处理受支持的项目操作。让外部 Agent 通过 `/api/agent/preflight` 检查本机服务，再读取 `/api/agent/capabilities` 确认可用流程。

<p align="center"><strong>支持的游戏格式</strong></p>
<table align="center">
  <tr>
    <td align="center"><a href="https://store.steampowered.com/app/529340/"><img src="assets/games/victoria-3.jpg" width="48" alt="维多利亚3 Victoria 3"></a><br><sub>维多利亚3</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/281990/"><img src="assets/games/stellaris.jpg" width="48" alt="群星 Stellaris"></a><br><sub>群星</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/236850/"><img src="assets/games/europa-universalis-iv.jpg" width="48" alt="欧陆风云4 Europa Universalis IV"></a><br><sub>欧陆风云4</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/394360/"><img src="assets/games/hearts-of-iron-iv.jpg" width="48" alt="钢铁雄心4 Hearts of Iron IV"></a><br><sub>钢铁雄心4</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/1158310/"><img src="assets/games/crusader-kings-iii.jpg" width="48" alt="十字军之王3 Crusader Kings III"></a><br><sub>十字军之王3</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/3450310/"><img src="assets/games/europa-universalis-v.jpg" width="48" alt="欧陆风云5 Europa Universalis V"></a><br><sub>欧陆风云5</sub></td>
  </tr>
  <tr>
    <td align="center" colspan="2"><a href="https://store.steampowered.com/app/3215050/"><img src="assets/games/surviving-mars-relaunched.jpg" width="48" alt="火星求生重制版 Surviving Mars Relaunched"></a><br><sub>火星求生重制版 · 稳定版</sub></td>
    <td align="center" colspan="2"><a href="https://store.steampowered.com/app/294100/"><img src="assets/games/rimworld.jpg" width="48" alt="环世界 RimWorld"></a><br><sub>环世界 · 预览</sub></td>
    <td align="center" colspan="2"><a href="https://store.steampowered.com/app/108600/"><img src="assets/games/project-zomboid.jpg" width="48" alt="僵尸毁灭工程 Project Zomboid"></a><br><sub>僵尸毁灭工程 · 预览</sub></td>
  </tr>
</table>

现有 Paradox 游戏工作流继续支持。火星求生重制版已提供首版稳定本地化流程；环世界和僵尸毁灭工程适配器尚未经过游戏内验证。以上状态仅表示适配器成熟度，不代表完整覆盖所有 Mod。

<p align="center">
  <img src="assets/readme/screenshot_cn1.webp" width="80%" alt="主界面预览">
</p>

---


## 3.2.1 游戏支持

火星求生 / 重制版现已提供首版稳定本地化流程：直接导入 FPK、翻译提取出的文本，
再导出一个多语言纯翻译补丁或完整国际化副本。工坊上传仍通过游戏自带的 Mod Editor
手动完成。[查看火星求生指南](zh/user-guides/surviving-mars.md)。

环世界与僵尸毁灭工程适配器标为 **Preview**，生成包尚未经过游戏内验证；现有 P 社游戏流程仍然保留。游戏状态不代表完整覆盖所有 Mod。
[更新说明](zh/developer/release-v3.2.1.md) ·
[独立 FPK 解包工具](https://github.com/Drlinglong/remis-fpk)。


## 核心工作流

Project Remis 围绕三个核心产品工作流构建：项目管理、增量更新复用，以及面向异常本地化条目的智能修复。

### 项目管理工作流

<p align="center">
  <img src="../website/public/assets/project-management-workflow.svg" width="90%" alt="项目管理工作流示意图">
</p>

### 增量更新工作流

<p align="center">
  <img src="../website/public/assets/incremental-update-workflow.svg" width="90%" alt="增量更新工作流示意图">
</p>

### 智能修复工作流

智能修复是本项目中最典型的 agentic workflow：系统收集损坏条目，构建上下文包，由修复 Agent 诊断并生成补丁，再通过验证环节循环收敛，最后输出可审阅的修复结果。

<p align="center">
  <img src="../website/public/assets/agentic-repair-workflow.svg" width="90%" alt="智能修复工作流示意图">
</p>

---

## ✨ 功能亮点

### 🏗️ 以项目为核心的工作流
告别 CLI 时代的繁琐操作！全新的桌面应用采用**项目管理**模式——创建项目、导入 Mod、一键翻译，所有进度自动追踪。

<p align="center">
  <img src="assets/readme/screenshot_cn2.webp" width="80%" alt="项目状态概览">
</p>

### 📚 强大的词典管理系统
内置智能词典，让 AI 像老玩家一样精准地翻译游戏术语。支持**拼音搜索、模糊匹配、缩写识别**，并可跨游戏管理多套词典。

<p align="center">
  <img src="assets/readme/screenshot_cn3.webp" width="80%" alt="词典管理">
</p>

### ✏️ 专业的校对工作区
翻译完成后，进入**并排对照**的校对模式。AI 初稿自动归档，方便你精修润色每一行文本。

<p align="center">
  <img src="assets/readme/screenshot_cn4.webp" width="80%" alt="校对工作区">
</p>

### 🛠️ 实用工具箱
内置**封面图制作器**等实用工具，更多功能持续开发中！

<p align="center">
  <img src="assets/readme/screenshot_cn5.webp" width="80%" alt="工具箱">
</p>

### ⚙️ 灵活的翻译配置
支持多款主流 AI 服务：**Gemini、OpenAI、DeepSeek、Grok、Ollama、NVIDIA NIM、OpenRouter** 等。5 款精美主题任你选择。

<p align="center">
  <img src="assets/readme/screenshot_cn6.webp" width="80%" alt="翻译配置">
</p>

---

## 📥 下载与安装

得益于全新的 **Tauri** 打包技术，安装变得前所未有的简单：

1. 📦 从 [Releases 页面](https://github.com/Drlinglong/Remis/releases/latest) 下载最新的 **安装包** (`.exe`)
2. 🖱️ 双击运行，按照安装向导完成安装
3. 🚀 启动应用，跟随**内置引导教程**完成 API 配置

> **💡 温馨提示**
>
> 本工具是 AI 翻译的"搬运工"，需要你自行准备 API 密钥。
> 首次启动时，应用会引导你选择 AI 服务（如 Gemini、OpenAI 等）并输入 API Key。
>
> **⚠️ 使用 API 可能产生费用，请妥善保管密钥！**

---

## 🚀 快速开始

应用内置了**交互式引导教程**，会一步步带你完成：

1. **配置 AI 服务** — 选择翻译引擎，输入 API 密钥
2. **创建翻译项目** — 导入 Mod 文件夹，选择游戏类型
3. **启动翻译** — 配置源语言和目标语言，点击开始
4. **校对精修** — 在校对工作区审阅并完善译文
5. **一键部署** — 将翻译成果部署到游戏目录

> 应用内置了 **3 个演示 Mod**（群星、维多利亚 3、EU5），你可以直接用它们来体验完整的翻译流程！

---

## 🤖 与 Codex 一起使用 Remis

Remis 是真正执行汉化的完整产品；仓库中的 Skill 负责教 Codex 如何通过本机 Agent API 安全地操作它。

1. 启动 Remis，打开 [Remis for Codex 页面](https://drlinglong.github.io/Remis/codex/)。
2. 把页面上的安装提示词复制给 Codex。
3. 每次开始工作流前，Codex 都会检查官方 GitHub 的最新 Release，并确认 Provider 设置。
4. 云端 API key 只能填入 **Remis 设置 > API 设置**，不要贴到 Agent 对话。明确选择的本地 Provider 可以不使用密钥。
5. 付费翻译、模型修复、导出、部署或覆盖之前，Remis 都要求用户明确批准。

开发者入口：

- [Agent API 快速开始](zh/developer/agent-api-quickstart.md)
- [多游戏本地化指南](zh/user-guides/multi-game-localization.md)
- [火星求生重制版本地化](zh/user-guides/surviving-mars.md)
- [Remis Agent Skill](../.agents/skills/remis-agent/SKILL.md)
- 本机 OpenAPI：`http://127.0.0.1:1453/docs`

---

## 🎮 在游戏中启用 Mod

完成翻译后，你需要在游戏中启用本地化 Mod：

1. 打开 `my_translation` 文件夹，找到生成的本地化包（如 `zh-CN-你的Mod名`）
2. 将这个文件夹复制到游戏的 `mod` 目录：
   - **维多利亚3**: `C:\Users\你的用户名\Documents\Paradox Interactive\Victoria 3\mod`
   - **群星**: `C:\Users\你的用户名\Documents\Paradox Interactive\Stellaris\mod`
   - **钢铁雄心4**: `C:\Users\你的用户名\Documents\Paradox Interactive\Hearts of Iron IV\mod`
   - **十字军之王3**: `C:\Users\你的用户名\Documents\Paradox Interactive\Crusader Kings III\mod`
3. 在游戏启动器的"播放集"中，同时启用**原 Mod** 和**汉化 Mod**
4. **关键一步**：确保**汉化 Mod** 的加载顺序在原 Mod **之下**

> 💡 应用也提供了**一键部署**功能，可以自动完成上述步骤。

---

## ❓ 故障排除

| 问题 | 解决方案 |
|------|----------|
| **翻译不生效** | 检查汉化 Mod 的加载顺序是否在原 Mod **之下** |
| **原 Mod 有假本地化文件** | 删除原 Mod `localization` 目录下除原语言外的其他语言文件夹 |
| **API 报错** | 检查 API Key 是否正确、账户余额是否充足 |
| **翻译质量不佳** | 尝试在词典管理器中添加专业术语，或在翻译时输入 Mod 主题描述 |

更多问题请参阅 [常见问题 (FAQ)](zh/user-guides/faq.md)。

> [!IMPORTANT]
> **🛑 关于“假本地化”（假中文）与翻译失效**
>
> 如果汉化 Mod 加载后不生效，最常见的原因是原 Mod 包含了“假本地化文件”。
>
> **什么是假本地化？**
> 许多 Mod 作者为了让所有语言的玩家都能运行 Mod（防止出现乱码 Key），会把英文文件复制一份并重命名为 `simp_chinese`、`french` 等。这就导致即使你加载了汉化 Mod，游戏也会优先读取原 Mod 里的这些“假中文”文件。
>
> **如何解决？**
> 1. 打开原 Mod 目录：`SteamLibrary\steamapps\workshop\content\[游戏ID]\[ModID]\localization`
> 2. **删除除原语言（如 english）以外的所有文件夹**。
> 3. *或者：如果您使用本工具的“一键部署”并选择覆盖模式，可以自动覆盖这些文件。*

---

## 📖 词典系统

### 工作原理
词典是一份"游戏术语对照表"。在翻译前，我们会把这份对照表交给 AI，让它在遇到特定术语时严格按照规定翻译。

**举例：**
- ❌ 没有词典：AI 可能把 `convoy` 翻译成"护航"、"车队"或"护卫队"
- ✅ 有了词典：AI 会统一翻译为"船队"

### 词典位置
你可以在应用的**词典管理器**中直接编辑，或手动修改以下文件：
- **Victoria 3**: `data/glossary/victoria3/glossary.json`
- **Stellaris**: `data/glossary/stellaris/glossary.json`

### 词典来源致谢
- **Victoria 3**: 维多利亚3 汉化 更新V1.2、Morgenröte 汉语、Better Politics Mod 简中汉化、牛奶汉化
- **Stellaris**: 鸽组汉化词典、Shrouded Regions 汉化词典、L网群星 mod 汉化集词典

---

## 🛠️ 技术亮点与硬核挑战 / Engineering Challenges

Project Remis 是一套工业级的全栈开发实践，针对复杂本地化工作流、AI 编排和桌面端原生集成提供了完整的工程解法。

### 🧩 1. Paradox YML 解析器与编码完整性保障
- **面临挑战**：P社本地化文件（.yml）格式特殊、语法严格，极易发生编码损坏和乱码污染（例如 UTF-8-BOM 与各类字符集冲突）。
- **工程解法**：自研了专用的解析与构建引擎（`file_parser.py` 与 `file_builder.py`），并在 CI 流程中引入了严密的多语言双校验机制（`JSON.parse` 校验与正则污染扫描），从源头杜绝译文被乱码污染。

### 🤖 2. 跨平台 AI 接口编排与智能词典系统
- **面临挑战**：通用 AI 翻译极易漏译或曲解游戏专有名词（例如把 `convoy` 直译为“护航”而非游戏术语“船队”）。
- **工程解法**：构建了高度解耦的 AI 服务工厂，支持主流大模型（Gemini、DeepSeek、OpenAI 等）。设计了基于拼音检索和模糊匹配的高性能本地词典系统，在翻译上下文生成阶段动态注入，确保翻译准确、地道。

### 💻 3. 混合式桌面端架构与多端集成
- **面临挑战**：在保持轻量化桌面端体验的同时，无缝调用底层复杂的 Python 本地化工作流。
- **工程解法**：采用 **Tauri (Rust)** 搭建桌面端外壳，使用 **React + Mantine UI** 打造现代化的精美界面，后端通过运行于本地的 **FastAPI** 承载业务逻辑，实现了极致的本地离线速度与原生级跨平台打包。

### 🧪 4. 本地数据库建模与自动化测试保障
- **面临挑战**：确保项目状态、词典配置、进度历史等本地数据安全持久化，同时具备健壮的抗风险能力。
- **工程解法**：基于 **SQLite + SQLAlchemy** 建立了一套严密的数据持久化方案，并通过仓库级 GitHub Actions 持续执行 Pytest、ESLint、Vitest、前端构建、Rust 检查与依赖审查。

---

## 🏛️ 项目架构

本项目采用 **Tauri + React + Python** 技术栈构建，实现了桌面级用户体验与强大的 AI 翻译引擎的完美结合。

```
remis-mod-factory/
├── src-tauri/                     # [桌面外壳] Tauri/Rust 桌面应用框架
│
├── scripts/
│   ├── react-ui/                  # [前端界面] React + Mantine UI
│   │   ├── src/
│   │   │   ├── pages/             # 页面组件 (项目管理/词典/校对/工具...)
│   │   │   ├── components/        # 可复用 UI 组件
│   │   │   └── hooks/             # 自定义 React Hooks
│   │   └── ...
│   │
│   ├── web_server.py              # [后端服务] FastAPI Web 服务器
│   ├── routers/                   # API 路由层
│   ├── services/                  # 业务服务层
│   │
│   ├── core/                      # [核心引擎] 可复用的底层功能模块
│   │   ├── api_handler.py         # AI API 处理器工厂
│   │   ├── gemini_handler.py      # Google Gemini 接口
│   │   ├── openai_handler.py      # OpenAI 接口
│   │   ├── glossary_manager.py    # 词典管理器
│   │   ├── file_parser.py         # P社 YML 文件解析器
│   │   └── ...
│   │
│   └── workflows/                 # [工作流] 翻译业务流程
│       └── initial_translate.py   # 初始翻译工作流
│
└── data/                          # [数据] 词典、配置、缓存
    ├── glossary/                  # 游戏词典
    └── remis.sqlite            # 本地数据库
```

> 想深入了解技术细节？请查阅 [开发者文档](documentation-center.md)。

---

## 🤝 贡献与反馈

这是一个在社区反馈中不断成长的开源项目。欢迎提交 Issue、PR 或任何形式的建议！

---

## 📜 许可协议

本项目采用**双许可证模式**：

1. **代码部分** (`.py`, `.jsx`, `.rs` 等源代码)
   采用 **[AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html)**

2. **数据与文档部分** (词典、`.md` 文档等)
   采用 **[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans)**

### ❤️ 致谢

如果你使用本工具制作了 Mod 汉化并上传到创意工坊，欢迎在描述中署名并附上仓库链接：

**`https://github.com/Drlinglong/Remis`**

---

<div align="center">
  <i>Roma Invicta!</i> 🦅
</div>
