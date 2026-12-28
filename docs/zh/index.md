# 中文文档索引

本目录包含 V3 Mod Localization Factory 项目的所有中文文档。

## 产品意图与契约
- [功能意图契约模板](product-intent-template.md) - 玲珑决定、Agent 核验、共同确认
- [项目文件发现与翻译上载](product-intent-project-file-discovery.md) - 已填写示例
- [项目管理产品意图](product-intent-project-management.md) - 长期工作空间、生命周期与磁盘事实
- [项目管理开发契约](developer/project-management-contract.md) - 数据边界、删除语义与当前差距
- [初次翻译与增量翻译产品意图](product-intent-translation-workflows.md) - 用户目标、失败语义与基线边界
- [翻译主流程开发契约](developer/translation-workflow-contract.md) - 当前实现、差异与回归测试
- [Victoria 3 国家形容词语义上下文](developer/vic3-country-adjective-context.md) - `TAG_ADJ` 定义/引用协同、语言契约、人工复核与扩展边界
- [部署产品意图](product-intent-deployment.md) - 文件复制、用户确认与启动器边界
- [Steam 工坊产品意图](product-intent-steam-workshop.md) - 发布素材、可选项目绑定、版本记录与上传边界
- [部署开发契约](developer/deployment-contract.md) - 预览、覆盖、文件写入与当前差距
- [校对产品意图](product-intent-proofreading.md) - 人工定稿、保存语义与功能边界
- [Agent 翻译审校产品意图](product-intent-agent-translation-review.md) · [实施计划](developer/agent-translation-review-plan.md) · [离线台账](developer/translation-review-ledger.md)
- [校对开发契约](developer/proofreading-contract.md) - 文件级保存、冲突保护与已知缺陷
- [术语表产品意图](product-intent-glossary.md) - 术语范围、上下文优先与禁止副作用
- [术语表开发契约](developer/glossary-contract.md) - 装载优先级、数据写入与当前差距
- [Model Arena 产品意图](product-intent-model-arena.md) - 小样比较、人工决定与禁止副作用
- [Model Arena 开发契约](developer/model-arena-contract.md) - 抽样、匿名投票、历史与导出边界
- [Issue #198 档案上下文 A/B 评测](developer/remis-archive-ab-benchmark.md) - 整链/完整 reference 批次、盲评、成本和 developer-only 抽检
- [Task Center 产品意图](product-intent-task-center.md) - 任务收件箱、结果找回与主页边界
- [Task Center 开发契约](developer/task-center-contract.md) - 状态、持久化、已处理语义与 Agent 读取边界
- [官方参考语料库产品意图](product-intent-reference-library.md) - 官方译文复用、维护交互与禁止副作用
- [官方参考语料库开发契约](developer/reference-library-contract.md) - 精确匹配、SQLite、后台任务与删除边界
- [智能工坊产品意图](product-intent-agent-workshop.md) - 格式安全护栏、自动写回与禁止语义重写
- [智能工坊开发契约](developer/agent-workshop-contract.md) - 扫描、有限重试、逐条写回与当前高风险差距
- [Mod 监控产品意图](product-intent-project-tracking.md) - 只读本地化变化探测与 Agent 边界
- [Mod 监控开发契约](developer/project-tracking-contract.md) - 快照、告警、调度与生命周期差距
- [封面图生成器产品意图](product-intent-thumbnail-generator.md) - 统一风格封面、输出与禁止副作用
- [封面图生成器开发契约](developer/thumbnail-generator-contract.md) - 512 PNG 当前实现与项目集成边界
- [Agent / Copilot 产品意图](product-intent-agent-copilot.md) - 同一聊天入口、计划批准、有限域执行与公开目标
- [Agent / Copilot 开发契约](developer/agent-copilot-contract.md) - Action Registry、工作流计划、终态与当前差距

## 快速开始
- [从零开始：第一次汉化](user-guides/getting-started.md) - **推荐首读**：项目管理建项 → 初次翻译 → 部署
- [常见问题解答 (FAQ)](user-guides/faq.md) - 常见问题和解决方案
- [Provider 配置速查](user-guides/provider-setup-index.md) - 设置 → API，各服务商入口
- [日志与诊断](user-guides/logs-and-diagnostics.md) - 出问题先看这里
- [工厂工作原理](user-guides/how_the_factory_works.md) - 流水线概念（原理向，非操作手册）

## 用户指南
- [深空当铺独立语言包](user-guides/probably-stolen.md) - 根据文本来源选择补丁、安装、重启与故障检查
- [从零开始：第一次汉化](user-guides/getting-started.md) - 项目制正确入口（先建项目，再初次翻译）
- [项目管理](user-guides/project-management.md) - 长期项目、路径、归档、删除与工作流入口
- [翻译合集](user-guides/translation-collections.md) - 组合同一游戏多个项目的语言输出并生成本地交付
- [Mod 监控](user-guides/project-tracking.md) - 监控本地化文件变化并进入增量翻译
- [增量翻译](user-guides/incremental-update.md) - Mod 更新后复用旧译文、只翻变更
- [导入已有译文](user-guides/import-existing-translations.md) - 半成品 / 翻译上载
- [一键部署](user-guides/one-click-deploy.md) - 装进游戏；可选清理假本地化
- [火星求生 Mod Editor 上传前检查](user-guides/surviving-mars-mod-editor-upload-preflight.md) - 处理中文显示乱码、Mod 副本辨认与 `Last Changes` 阻断
- [假本地化说明](user-guides/fake-localization.md) - 假中文原理；优先内置清理，手动为备用
- [校对](user-guides/proofreading.md) - 三栏编辑器、补丁模式、保存与验证
- [智能工坊](user-guides/agent-workshop.md) - 扫描格式问题并用 AI 修复
- [模组档案馆](user-guides/mod-archive.md) - 整理、发布和审阅可追溯项目档案
- [词典与词汇表](user-guides/glossary.md) - 主词典 / 额外词典 / 项目词典与翻译启用
- [模型竞技场](user-guides/model-arena.md) - 正式翻译前比较 2 或 3 个候选模型
- [任务中心](user-guides/task-center.md) - 查看后台进度、失败、结果和全部日志
- [官方参考语料库](user-guides/reference-library.md) - 检测游戏、建立、更新和删除本地官方译文索引
- [常见问题解答 (FAQ)](user-guides/faq.md) - 常见问题和解决方案
- [工厂工作原理](user-guides/how_the_factory_works.md) - 原理向流水线说明
- [日志与诊断](user-guides/logs-and-diagnostics.md) - 日志在哪、怎么看、如何反馈
- [校验与错误目录](user-guides/error-catalog.md) - 变量损坏、格式标签等白话解释
- [Provider 配置速查](user-guides/provider-setup-index.md) - API / 本地模型总入口（客户端设置页优先）
- [使用 Ollama 进行本地化翻译](user-guides/using_ollama.md) - Ollama 补充说明
- [使用自定义 OpenAI API](user-guides/using_custom_openai_api.md) - 自定义接口补充说明
- [套壳语言与项目维护](user-guides/shell-languages.md) - 独立项目建议与基线边界
- [使用 ModelScope 与 SiliconFlow](user-guides/using_modelscope_and_siliconflow.md) - 魔搭 / 硅基流动补充说明
- [工具：封面图生成器](user-guides/tools-thumbnail-generator.md) - 制作并下载本地化 Mod 封面

## 安装与配置
- [开发环境搭建指南](developer/development-setup.md) - 仓库开发环境说明
- [CI、依赖维护与仓库门禁](developer/ci-setup.md) - GitHub Actions、Dependabot 与本地等价命令

## Remis Agent / Copilot（3.2.0 stable / Agent Preview）
- [Copilot 文档入口](copilot/README.md) - `user-help` / `agent-planning` / 固定操作契约
- [Remis 小助手用户指南](user-guides/remis-assistant.md) - 在同一聊天框问问题、批准计划和检查结果
- [Copilot 与 Agent 双层语料边界](copilot/rag-corpus-boundary.md) - 两层索引白名单、优先级与排除项
- [Agent 操作说明书](copilot/agent-operations.md) - 可提议操作、禁止改源码、引导 GitHub 反馈
- [3.2.0 发布冒烟与风险清单](developer/release-v3.2.0-smoke-test.md) - 发版前验证、失败定位与已知边界

## 开发者文档
- [v3.2.2 发布准备与验证](developer/release-v3.2.2.md) - bugfix、QoL、火星工作流与候选安装包验证
- [深空当铺文本加载与补丁选择](developer/probably-stolen-runtime-and-patch-selection.md) - CSV、JSON、IL、固定语言方法和自带英文补丁的不同交付路径
- [深空当铺 Agent 实现契约](developer/probably-stolen-agent.md) - 当前实现与覆盖边界，链接可执行操作参考
- [深空当铺 2026-10-31 验收](developer/probably-stolen-validation-20261031.md) - 日语、法语游戏内实测范围及离线回归
- [深空当铺早期适配调查](developer/probably-stolen-adapter-research.md) - 历史格式证据，不作为当前能力声明
- [文档状态说明](../docs_status.md) - 当前文档入口与历史记录说明
- [AI 智能体开发规章](../agent.md) - 已降级的兼容入口；当前规则以根目录 `AGENTS.md` 为准
- [架构概述](developer/architecture.md) - 系统架构和设计
- [RAG 架构与模型选型](technical/rag-design.md) - 本地/云端双轨制 RAG 设计与模型选型方案（工程选型，非用户语料）
- [重构决策指南](developer/refactor_decision_guide.md) - 什么时候该补丁，什么时候该重构
- [v3.3.0 发布准备](developer/release-v3.3.0.md) - 修复、高级 Agent API、实验功能边界与词典附件
- [v3.4.0 候选与验证](developer/release-v3.4.0.md) - token 换序修复、命令参考、火星项目创建与工坊上传测试功能
- [发布构建脚本指南](developer/build-release-script-guide.md) - Tauri 安装包流水线与历史便携 ZIP 流程
- [Feature Flags 说明](developer/feature_flags.md) - 前端实验功能开关
- [动态标签验证器与工具](developer/dynamic_tag_validator_and_tools.md) - 当前验证器相关说明
- [Victoria 3 国家形容词语义上下文](developer/vic3-country-adjective-context.md) - Issue #207 生产 MVP、版本化资源与维护门禁
- [Key context 因子实验](developer/key-context-factorial-benchmark.md) - 试验组、fixture、成本估算与质量评审方法
- [多文件并行处理架构说明](developer/parallel-processing.md) - 并行处理技术详解
- [Context Archive Demo 金标评分](developer/context-archive-demo-benchmark.md) - 一条命令复跑视界信号与毒圣骑士评分
- [Workshop 描述生成器指南](developer/workshop_description_generator_guide.md) - 工具说明
- [Steam 工坊与发布素材](user-guides/steam-workshop.md) - 工作区、素材版本、开发版 SDK 准备与私密上传引导
- [Steam 工坊开发契约](developer/steam-workshop-contract.md) - 发布工作区、资产版本与开发版上传契约

## 词典系统
- [词典与词汇表（用户向）](user-guides/glossary.md) - **客户端怎么用**：主词典 / 额外词典 / 项目词典
- [术语表产品意图](product-intent-glossary.md) - 适用范围、优先级、确认与非目标
- [术语表开发契约](developer/glossary-contract.md) - 当前实现、意图差距与测试门禁
- [词典系统概览](glossary/overview.md) - 机制与文件结构（偏开发/进阶）
- [词典工具使用](glossary/tools-guide.md) - parser.py / validator.py（开发向）
- [系统机制说明](glossary/system-mechanism.md) - 技术实现详解
- [碧蓝档案词典](glossary/blue-archive-guide.md) - 特定主题词典

## 导航
- [English Documentation](../en/index.md) - English documentation index
- [归档文档](../archive/README.md) - 历史记录与旧版总览
- [开发历史归档](../archive/developer-history/README.md) - 重构总结与设计冻结文档
- [返回文档中心](../documentation-center.md) - 返回文档中心
