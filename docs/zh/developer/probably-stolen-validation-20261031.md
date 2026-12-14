# 深空当铺独立语言包验收记录（2026-10-31）

本页是版本化证据记录，不替代[当前操作参考](../../../.agents/skills/remis-agent/references/probably-stolen.md)。
状态来源必须区分用户实测、agent 文件核对和合成测试；新版本需要重新核对。

## 游戏内验收

玲珑在本聊天中于 2026-10-31（Australia/Sydney）明确确认：
“游戏内实测确认日语、法语的人名、文本、游戏内UI都已经正常显示。”
这是用户实测反馈，agent 没有把离线测试描述为自己操作游戏获得的结论。

| 项目 | 已确认范围 | 尚不能据此确认 |
|---|---|---|
| CyberElectronics 原 Mod 1.4.140 + 独立六语包 | 日语、法语的人名、文本、游戏内 UI 正常显示 | 德语、俄语、西班牙语、波兰语游戏内验收；所有剧情和存档兼容性 |
| Remis First Visit 中文示范 + 独立七语包 | 较早的用户反馈确认重启后日语名字和对白生效 | 其余六语的游戏内验收 |

安装版为 0.46D；这轮运行时针对安装版参考程序集构建。不存在“所有 Mod 均已运行验证”的结论。
产品能力和通用构建收据中的 `runtime_verified: false`继续表示通用能力未获全面验收；
本页记录具体组合的人工验证，不把这一布尔字段全局改成 true。

## 可核对的交付身份

- Cyber 独立包 ID：`remis.translation.d4ede5b02de8e1739a23649f`，依赖 `CyberElectronics`。
- 目标语言：de / ja / ru / fr / es / pl；每语 5,729 条，共 34,374 条。
- 增量每语复用 4,642 条，补翻 1,087 条，移除 1 条；复用译文逐条一致。
- 最终修复只改变自有运行时及导出记录；六份 CSV、来源绑定和原 Mod 均未修改。
- 自有运行时 SHA-256：`ff9b83e21f0757e8c86ecc0f8f5f38054425c3b69b701cf99c1b2242365da848`。
- 已部署 ZIP SHA-256：`8902c24312ca6b59821c6e69226f348031a531f58ad1a734f82ccb7bebc7ef58`。
- 51 项真实 Harmony 合成宿主检查通过；85 项相关 Python 回归通过；官方扫描器
  `Refused=False`、`HardFlags=0`、101 个方法，声明 files / reflection-external / dynamic-code。
- 原 Mod 和独立包同时启用；安装旧包保留在 Mods 外的 `.remis-language-updates/<run>/previous`。
- 未上传创意工坊。测试、部署和本地 Git 提交不是发布或合并主线的证明。

原 DLL 的来源约束仍然有效：

| 原 DLL | SHA-256 |
|---|---|
| Pawnshop.ModRuntime.dll | `0b7cd23d8bcb8f698d2e974f27ba42f1d128774ef76914437ddc895bd56bf1aa` |
| CyberElectronics.Items.dll | `2a59ed3dd767136940fe270962e67137318e237956989d76686053a038fbcdaa` |
| CyberElectronics.Npcs.dll | `b4ff80beee62761b2a6ddead40e73e4eaf5f85690b563cf135e501fc143cbd79` |
| CyberElectronics.dll | `97832519de593c2ade3ccfbd90f5f666c6dfeb65e00194ea302d78022e38eb55` |
| ProbablyStolenEnglishTranslationPatch.dll | `bbcc63e73d6168f53fbe07272fdb0f31532c80fdff1ac94155599d1b3ce9e1dd` |

MVID、具体文本位置与原值保存在包的 `remis-bindings.json`，不是靠版本字符串猜测。
私有部署收据在本 worktree 的 `outputs/probably-stolen/runtime-fix-20261031/`；
该目录受忽略规则保护，不随 Git 分发。通用代码、自有编译产物、测试和本页的非敏感证据随提交保留。

## 如何重跑

从仓库根运行开发 launcher 和预检，核对实际能力。使用用户安装的游戏与合法编译器路径；
依赖不随本项目重新分发，下面的参数是本地变量而非固定开发者机器路径。

```powershell
./tools/probably_stolen_companion/tests/run-managed.ps1 `
  -GameRoot $GameRoot -Compiler $Compiler -Python $Python `
  -NewtonsoftPath $NewtonsoftNet45 -OutputDirectory $FreshDiagnosticDirectory
```

此测试编译自有 Fixture，不执行社区 Mod DLL；使用真实 Harmony 和 .NET Framework 宿主。
游戏 Harmony 在 .NET 8 宿主下并不等价。官方 ModScanner 的辅助宿主则使用兼容的 .NET 运行时；
应以扫描结果字段判定，不能将“发现已声明能力”的辅助进程退出码直接当成游戏拒绝。
发布构建用 `tools/probably_stolen_companion/build-managed.ps1` 生成 DLL 与 `build.json`，
两者的源码与二进制哈希必须一致。示范适配器有自己的构建与测试脚本。

这次故障的回归顺序是：先把 Fixture 的 `ShouldTranslate` 改成仅英语条件，确认旧运行时失败；
再验证修复后的六语与三入口。仅以恒为 true 的模拟开关跑通词典重载，不足以证明真实 Mod 生效。

## 文档与工程收尾

同日收尾验证：相关 Python / Agent / MCP 测试 232 项通过、1 项因 Windows 符号链接创建不可用而跳过；
新增版本化示范适配器从其新位置构建，19 项真实 Harmony 检查通过。
Python 架构约束、compileall、技能结构校验及 173 个本地 Markdown 链接检查通过。
Agent 能通过 capabilities 发现 `/projects/{id}/files`、受管文件 ID 和带备份的本地更新能力。
此次没有修改前端、重新翻译或再次部署游戏包；翻译输出、运行状态与私有收据保持在忽略目录中。
