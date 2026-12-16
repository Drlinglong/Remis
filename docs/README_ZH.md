<div align="center">
  <img src="../website/public/assets/remis-logo.png" width="88" alt="Remis 标志">
  <h1>Remis · 游戏 Mod AI 本地化</h1>
  <p><a href="../README.md">English</a> · 简体中文 · <a href="README_RU.md">Русский</a> · <a href="https://drlinglong.github.io/Remis/engineering/?lang=zh">工程设计</a></p>
</div>

喜欢的 Mod 没有中文？把 Mod 文件夹导入 Remis，就能批量汉化。Remis 会参考游戏词典统一译名，按游戏格式检查变量和颜色标签。作者更新 Mod 后，你可以保留已有译文，只翻新增和改动的部分。

[下载 Windows 安装包](https://github.com/Drlinglong/Remis/releases/latest) · [搭配 AI Agent 使用](https://drlinglong.github.io/Remis/codex/?lang=zh) · [查看官网翻译示例](https://drlinglong.github.io/Remis/?lang=zh#example)

免费开源，适用于 Windows。可以用本地模型，也可以接入自己的云端 AI 服务，后者可能产生费用。

## 支持的游戏

<table align="center">
  <tr>
    <td align="center"><a href="https://store.steampowered.com/app/529340/"><img src="assets/games/victoria-3.jpg" width="48" alt="维多利亚 3"></a><br><sub>维多利亚 3</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/281990/"><img src="assets/games/stellaris.jpg" width="48" alt="群星"></a><br><sub>群星</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/236850/"><img src="assets/games/europa-universalis-iv.jpg" width="48" alt="欧陆风云 4"></a><br><sub>欧陆风云 4</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/394360/"><img src="assets/games/hearts-of-iron-iv.jpg" width="48" alt="钢铁雄心 4"></a><br><sub>钢铁雄心 4</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/1158310/"><img src="assets/games/crusader-kings-iii.jpg" width="48" alt="十字军之王 3"></a><br><sub>十字军之王 3</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="https://store.steampowered.com/app/3450310/"><img src="assets/games/europa-universalis-v.jpg" width="48" alt="欧陆风云 5"></a><br><sub>欧陆风云 5</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/3215050/"><img src="assets/games/surviving-mars-relaunched.jpg" width="48" alt="火星求生重制版"></a><br><sub>火星求生重制版</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/4348910/"><img src="assets/games/probably-stolen.jpg" width="48" alt="深空当铺"></a><br><sub>深空当铺</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/294100/"><img src="assets/games/rimworld.jpg" width="48" alt="环世界"></a><br><sub>环世界 · 预览</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/108600/"><img src="assets/games/project-zomboid.jpg" width="48" alt="僵尸毁灭工程"></a><br><sub>僵尸毁灭工程 · 预览</sub></td>
  </tr>
</table>

[查看各游戏的入口与版本要求](#各游戏的入口与版本要求) · [浏览完整功能](https://drlinglong.github.io/Remis/features/?lang=zh)

## 实例 · 《维多利亚 3》的事件翻译

仓库自带的演示 Mod《最后一位罗马人》用中文写作，这里展示它如何译成英文。下面是事件 5 的简短改写。词典给出「蕾姆丝 → Remis」，游戏会用当前国家名替换 `[Root.GetCountry.GetName]`，而 `#r` 与 `#!` 之间的「希腊火」在游戏里会以红色显示。

| | 事件文本 |
| --- | --- |
| 中文原文（改写） | 在蕾姆丝的建议下，`[Root.GetCountry.GetName]`的军队已装备`#r 希腊火#!`。 |
| 英文译文（改写） | At Remis’s suggestion, `[Root.GetCountry.GetName]` has armed its troops with `#r Greek Fire#!`. |
| 游戏效果（示意） | At Remis’s suggestion, Greece has armed its troops with **Greek Fire**. |

<p align="center">
  <img src="../website/public/assets/review-zh.png" width="88%" alt="《最后一位罗马人》事件 2 的校对界面，逐条对照中文原文、AI 初稿和英文最终译文">
</p>

[在官网切换事件并查看完整条目](https://drlinglong.github.io/Remis/?lang=zh#example) · [演示原文](../assets/release_demo_content/demos/Test_Project_Remis_Vic3/localization/simp_chinese/remis_demo_l_simp_chinese.yml) · [英文译文](../assets/release_demo_content/translations/en-Test_Project_Remis_Vic3/localization/english/remis_demo_l_english.yml)

## 翻完之后还能做什么

- **Mod 更新时只补翻变化。** Remis 将新版原文与项目归档对照，保留可以安全复用的译文。例如，新版共 1,000 条，其中 26 条改写、12 条新增。保留其余 962 条的译文，这次只需处理 38 条。已有汉化也可以先导入作为更新基线。[增量翻译](zh/user-guides/incremental-update.md) · [导入已有译文](zh/user-guides/import-existing-translations.md)
- **统一术语。** 翻译时，Remis 会按项目和词典设置把相关术语和备注交给模型。比如在《维多利亚 3》的海运语境，`convoy` 可统一译为「船队」。随软件提供的资料包括《维多利亚 3》和《群星》的社区词典，以及根据官方译文整理的《火星求生》和《深空当铺》参考词典。[词汇表管理](zh/user-guides/glossary.md)
- **逐条校对和校验。** 在 **质量与术语 → 校对** 对照原文、AI 初稿和最终译文，调整角色口吻，再检查变量和格式。[校对指南](zh/user-guides/proofreading.md)

[完整功能目录](https://drlinglong.github.io/Remis/features/?lang=zh)还介绍语言槽位套壳、Mod 档案馆、翻译合集、Steam 创意工坊管理和云端 Batch 等功能。

## 快速开始

1. 从 [Releases](https://github.com/Drlinglong/Remis/releases/latest) 下载并运行 Windows 安装包。
2. 在 **设置 → API 设置** 选择翻译服务和模型。云端服务可能产生费用，密钥填写在 Remis 设置中。本机也可连接 Ollama。[服务商配置](zh/user-guides/provider-setup-index.md)
3. 打开 **项目管理 → 创建新项目**，选择 Mod 根目录、游戏和原文语言。随后进入 **初次翻译**，选择项目及目标语言。也可以先用随软件提供的《群星》《维多利亚 3》或《欧陆风云 5》演示 Mod 熟悉流程。
4. 查看译文和校验结果，再按对应游戏的指南安装或启用翻译。Paradox 游戏通常需要在播放集中同时启用原 Mod 和独立汉化 Mod，并把汉化 Mod 放在原 Mod 下方。[从零开始](zh/user-guides/getting-started.md) · [一键部署](zh/user-guides/one-click-deploy.md)

如果游戏仍显示原文，先检查加载顺序和原 Mod 是否包含占位语言文件。[假本地化排查](zh/user-guides/fake-localization.md) · [常见问题](zh/user-guides/faq.md)

## 让 AI Agent 帮你翻

启动 Remis，将 [Remis for Codex](https://drlinglong.github.io/Remis/codex/?lang=zh) 上的安装提示交给 Codex 或其他兼容 Agent。Agent 通过本机接口检查游戏和项目能力，Remis 执行并记录任务。以下请求可直接复制。

- 「用 Remis 只读检查这个 Mod 的目录。告诉我能导入哪些文本、可识别多少条，以及哪些地方需要我判断。」
- 「原 Mod 更新了。先比较新版和上次归档，告诉我有多少条可以复用、有多少条需要补翻。」
- 「为这个 Mod 制定简体中文翻译计划。先列出模型和交付方式，等我确认后再执行。」

付费翻译、模型修复、导出、部署或覆盖均需要明确授权。桌面端内置的 **Remis Copilot** 也能回答产品问题，并操作受支持的项目。[Remis Copilot 指南](zh/user-guides/remis-assistant.md) · [Agent API 快速开始](zh/developer/agent-api-quickstart.md) · [Remis Agent Skill](../.agents/skills/remis-agent/SKILL.md)

### 各游戏的入口与版本要求

《环世界》和《僵尸毁灭工程》的适配仍处于预览阶段，生成的翻译包尚待游戏内验证。[多游戏本地化指南](zh/user-guides/multi-game-localization.md)

- **《火星求生重制版》**支持导入 FPK、翻译提取出的文本，再生成多语言纯翻译补丁或完整国际化副本。创意工坊上传通过游戏自带的 Mod Editor 完成。[火星求生指南](zh/user-guides/surviving-mars.md) · [独立 FPK 解包工具](https://github.com/Drlinglong/remis-fpk)
- **《深空当铺》**：Remis v3.6.1 稳定版安装包提供可编辑的多语言参考词典，可在 **质量与术语 → 词汇表管理** 查到。[v3.7.0 Agent 预览版](https://github.com/Drlinglong/Remis/releases/tag/v3.7.0-agent-preview.1) 支持通过 Agent 导入原生 CSV 或受支持的托管文本，并制作与原 Mod 同时启用的独立语言包。[词典数据](../assets/release_glossaries/probably_stolen/glossary_candidate.json) · [独立语言包指南](zh/user-guides/probably-stolen.md) · [Agent 操作参考](../.agents/skills/remis-agent/references/probably-stolen.md)
- **《维多利亚 3》**：Remis [v3.7.0 Agent 预览版](https://github.com/Drlinglong/Remis/releases/tag/v3.7.0-agent-preview.1) 支持在校对页用例值试读带变量的译文，并在 **工具 → 界面预览与试读** 中查看受支持的游戏或 Mod 界面。[试读与预览指南](zh/user-guides/vic3-preview.md)

原生云端 Batch 与简繁及地区用词转换通过外部 Agent 使用。云服务接受 Batch 并由 Remis 保存任务 ID 后，可以关机，之后重新启动 Remis 即可取回并校验结果。[原生 Batch Skill](../.agents/skills/remis-native-batch/SKILL.md) · [简繁转换 Skill](../.agents/skills/remis-chinese-conversion/SKILL.md) · [高级 API 可用范围](zh/developer/advanced-agent-policy.md)

## 工程设计

桌面端采用 Tauri 和 React，FastAPI 服务运行在本机，SQLite 保存项目状态和译文归档。各游戏的解析器保留本地化键和格式，把完整原文与相关词典交给模型。程序检查输出的变量、标签与文件结构。智能修复用校验结果指导模型生成补丁，再验证修复结果并交给用户审阅。

<p align="center">
  <img src="../website/public/assets/agentic-repair-workflow.svg" width="90%" alt="智能修复流程，从异常条目和校验诊断到模型修复、再校验和人工审阅">
</p>

[工程设计与工作流图](https://drlinglong.github.io/Remis/engineering/?lang=zh) · [Aventine 开放评测](https://drlinglong.github.io/Remis/aventine/) · [开发者文档](documentation-center.md)

## 贡献、致谢与许可

欢迎提交 [Issue](https://github.com/Drlinglong/Remis/issues) 或 PR。感谢《维多利亚 3》的维多利亚3 汉化 更新V1.2、Morgenröte 汉语、Better Politics Mod 简中汉化、牛奶汉化，以及《群星》的鸽组、Shrouded Regions 和 L 网群星 Mod 汉化集的译者与词典维护者。如果你使用 Remis 制作并分享了汉化，欢迎在发布说明里附上[项目链接](https://github.com/Drlinglong/Remis)。[社区词典来源名单](zh/glossary/tools-guide.md#词典来源说明)

源代码采用 [AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html)。词典和文档等内容采用 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans)。
