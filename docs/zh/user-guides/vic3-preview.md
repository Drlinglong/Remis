# Victoria 3 变量试读与界面预览

## 在校对页读译文

在 **校对** 里打开 Victoria 3 项目，选择要读的文件，在条目模式开启 **Vic3 试读**。这一步不需要游戏目录。

例如，原始译文中有五处表达式。

```text
[ROOT.GetCountry.GetName][ROOT.GetCountry.GetRuler.GetPrimaryRoleTitle][ROOT.GetCountry.GetRuler.GetFullName]前往[SCOPE.sCountry('host').GetName]的[SCOPE.sCountry('host').GetCapital.GetCityHubName]进行访问。
```

试读时可以直接读到这句话。

> 英国国王乔治五世前往法国的巴黎进行访问。

- **对照三列**。同一行先根据源文本分配例值，再按各列原有的语序显示。比如源文先提英国、再提法国，译文把法国放在句首，两个国家的身份仍然相同。鼠标停在一个词上，三列中对应的变量会一起高亮。不同条目会重新分配自动例值。
- **点击带下划线的词**。可以查看表达式，把“乔治五世”改成“爱德华七世”，或选择 **还原默认**。琥珀色的表达式暂时没有例值，也可以点击填写。内置例值有中文和英文，其他语言默认用英文例值。
- **查看引用**。如果一句话通过 `$KEY$` 引用了同一文件里的其他词条，三列会分别取该词条的源文、初稿和最终译文。跨文件引用、嵌套表达式和复杂的条件分支可能仍然显示原始代码。
- **检查变量差异**。最终译文多出或缺少变量时，会显示带正负号的数量。这里按原始写法逐个计数。词序变动、指代是否正确、句子是否顺口，仍需要人读一遍。
- **修改译文**。展开 **编辑译文** 即可修改带原始表达式的文本，试读会随之更新。关闭试读可恢复通常的校对视图。照常使用校验和保存功能。

自定义例值只影响显示。Remis 将例值按表达式保存在当前应用的本地存储里，跨项目、跨语言共用。已识别的部分格式变体也共用例值。浏览器限制存储时，页面会提示例值仅本次有效。例值不会写入译文或发送给模型。单独打开的离线版和 Remis 应用通常使用不同的存储。

## 单独读一份本地化文件

在 **工具** 的内置示例页点 **选择文件**，只选本地化 `.yml` 文件即可。可以按键名或原始文本搜索，点击 **查看原文** 对照变量。每页显示 30 条，同一个键会显示最后读到的值。此视图只读，修改翻译请回到校对页。已加载游戏时，先点 **回到示例**，即可切回独立文件试读。

## 在工具页看事件窗口

打开 **工具 → 界面预览与试读**。内置的“国事访问”示例可以直接试用，也可在 **粘贴一句话试读** 中放入自己的文本。

1. 选择 **打开游戏目录**，指向 `Victoria 3` 或其中的 `game`。只选 `gui` 子目录也能读布局，但会缺少事件、译文、字体和图片。
2. 如需预览 Mod，选择 **加载 Mod**，指向包含 `gui`、`events` 或 `localization` 的 Mod 根目录。**选择文件** 可以再叠加一批单独的 `.gui`、事件 `.txt` 和本地化 `.yml`。同一路径以最后一层为准。单独预览布局时至少要有一个包含窗口或类型的 `.gui`。
3. 在 **窗口或类型** 中按名称或文件筛选，然后选一个关联事件。原版可以试 `event_window_2char` 的 `character_events.3`。安装了包含故事窗口的 AADG 版本时，可以试 `event_window_aadg_story` 的 `aadg_subjects_governor_events.1`。
4. 切换 **文本语言** 看不同译本，或更改例值试试长名字。用滚轮查看滚动区。点击画布上的控件可查看尺寸、定义位置和展开后的属性。打开 **诊断** 查看找不到的资源、需由游戏计算的表达式和可能溢出的文字。
5. 点 **查阅词条**，可同时利用原版和 Mod 的本地化表来阅读文本。用键名或原始表达式搜索，点 **返回窗口** 回到刚才的事件。
6. 外部文件改动后，目录模式可用 **重新读取**。如果系统使用文件列表选择器，请重新选择文件或目录。选 **回到示例** 可卸下资源。

预览只读取本机选定的资源，不运行游戏、事件效果或按钮脚本。人物身份、条件选项和数值可能与存档不同。可关闭示例图片，或自行指定视频静帧。示例肖像、静帧都不能代表实际事件中的人物或视频。复杂布局、动态列表、字体回退和材质也可能与游戏有差异。应在游戏内确认关键界面的最终效果。

## 看社区 Mod 的自定义面板

在加载游戏和 Mod 之后，可以直接在 **窗口或类型** 里选面板或某个控件类型。无需先选择事件。比如加载 Realms of Exether 后，输入 `roe_domains_window` 可以看占星术，`magic_panel` 可以看国土术式，`generate_retainer_type` 可以看招募卡片的布局。

要看单独发布的汉化包，点 **叠加翻译包**，选择包含 `localization` 的根目录，再把 **文本语言** 切到 **简体中文**。翻译包只提供本地化文件，保留原 Mod 的窗口、字体和美术资源。**选择文件** 叠加的单独译文优先。点译文目录旁的 × 可以卸下翻译包，换 Mod 也会卸下翻译包。

如果试读栏有 **预览界面条件**，展开后可以模拟部分开关、页签和数字条件。比如在 `roe_domains_window` 勾选 `hide_domain_tutorial` 和 `show_dragon_constellation`，点击 **应用条件**，左栏会从说明切换到巨龙星宫。选择 `arcana_id_gryphon_item`，切换 `Scope.GetValue` 可以检查不同等级卡牌的名称和说明。点 **全部还原** 或切换窗口会清掉条件。

还可以用下面几个面板检查译文在不同条件下的排版。

- **契约佣兵**。在 Realms of Exether 的 `retainer_management_panel` 中，默认展示一名示例人物。展开 **预览界面条件**，把五个槽位都设为 **占用** 并应用，即可检查五个人名和人气说明能否同时放下。选择 **空闲** 可以查看空位。预览会按群像、半身或事件构图调整静态示例肖像。
- **公司总览**。加载 Improved Company List，选择 `companies_panel`，在 **预览界面条件** 中勾选 `mod_hide_building_filters` 并应用，可以检查建筑筛选图标展开后的布局。
- **统计面板**。加载 DA GUI for 1.10，选择 `statistics`。在试读栏的 **统计指标** 中切换建造力、帝国 GDP 等指标。带有 **示例数据** 标记的国家排名、旗帜和数值仅供检查排版。取消 **用例值试读** 可以清空图表。

预览不加载存档。日期、建造量等数字是可编辑的试读例值。尚未支持的列表和图表可能留空，部分脚本提示仍显示原始表达式。连接线根据静态坐标绘制，颜色与材质可能有差异。**诊断** 会列出模板展开失败、运行时数据依赖等提示，其中一部分来自整个目录，不一定影响当前窗口。若遇到姓名末尾疑似把 `#!` 写成 `#` 的情况，试读会临时补全结束符，并显示 `format-end` 诊断。源文件保持原样。

## 构建独立离线版

在仓库根目录执行以下命令，使用前端项目已经安装的依赖。

```powershell
Set-Location scripts/react-ui
npm run build:vic3-preview
```

用 Edge 或 Chrome 打开仓库内的 `build/vic3-preview/Remis-Vic3.html`。此文件只包含预览器与内置示例，游戏和 Mod 资源需在本机选择。

开发时可选用下面的命令在本机复查两个事件窗口。将路径换成本机目录，并使用已安装的 Playwright Chromium。测试在离线页面里模拟目录选择，读取实际文件，输出截图到上述构建目录。

```powershell
$env:VIC3_GAME_DIR = 'D:\SteamLibrary\steamapps\common\Victoria 3\game'
$env:VIC3_MOD_DIR = 'D:\Mods\AADG'
node scripts/test-vic3-local.mjs
```

也可以用同一游戏目录测试其他 Mod。下面的命令会把截图和 `report.json` 写入构建目录的 `panels` 子目录。没有翻译包时可省略 `VIC3_TRANSLATION_DIR` 并使用 `english`。脚本检查画布、页面异常和网络请求，具体的布局和文案仍要查看截图。

```powershell
$env:VIC3_MOD_DIR = 'D:\SteamLibrary\steamapps\workshop\content\529340\3279217222'
$env:VIC3_TRANSLATION_DIR = 'D:\SteamLibrary\steamapps\workshop\content\529340\3284862608'
$env:VIC3_LANGUAGE = 'simp_chinese'
node scripts/test-vic3-panels.mjs roe_domains_window magic_panel generate_retainer_type
```

测试统计面板时，将 `VIC3_MOD_DIR` 指向 DA GUI，清空 `VIC3_TRANSLATION_DIR`，设置 `$env:VIC3_TEST_METRICS = 'all'` 后执行 `node scripts/test-vic3-panels.mjs statistics`。脚本会切换各项指标，检查标题、试读内容和示例行的显示开关。

布局实现参考了[社区的窗口布局笔记](https://github.com/Victoria-3-Modding-Co-op/gui-docs/blob/main/03-widgets-and-layout.md)和 [Paradox Modding Toolkit 的 GUI 编辑器说明](https://paradoxtoolkit.jdeffner.com/docs/gui-editor/)。这些资料用于理解布局属性，实际渲染效果以本机资源和游戏为准。
