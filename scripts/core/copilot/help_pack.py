"""Allowlisted, agent-selected help skills for Remis Help Copilot."""

from __future__ import annotations

import json
import logging
import os
import re
from functools import lru_cache
from typing import Any, Literal

from scripts.app_settings import RESOURCE_DIR

logger = logging.getLogger(__name__)

GroundingLevel = Literal["strong", "weak", "none", "policy"]
MAX_SELECTED_SKILLS = 3

# The model sees only this manifest. It chooses skill IDs, never filesystem paths.
HELP_SKILLS: dict[str, dict[str, Any]] = {
    "getting_started": {
        "title": "从零开始",
        "description": "第一次使用 Remis、创建项目、初次汉化和完整新手流程。",
        "resources": ("zh/user-guides/getting-started.md",),
    },
    "project_management": {
        "title": "项目管理",
        "description": "创建和维护长期 Mod 汉化项目，处理路径、归档、删除与工作流入口。",
        "resources": ("zh/user-guides/project-management.md",),
    },
    "mod_archive": {
        "title": "Mod 项目档案",
        "description": "分析项目叙事上下文，审核候选，并发布供翻译使用的不可变档案。",
        "resources": ("zh/user-guides/mod-archive.md",),
    },
    "provider_setup": {
        "title": "Provider 配置总览",
        "description": "选择 Provider，理解 API Key、Base URL、模型和配置入口。",
        "resources": ("zh/user-guides/provider-setup-index.md",),
    },
    "ollama_setup": {
        "title": "Ollama 配置",
        "description": "安装、配置或排查 Ollama 本地模型服务。",
        "resources": ("zh/user-guides/using_ollama.md",),
    },
    "custom_openai_setup": {
        "title": "自定义 OpenAI API",
        "description": "配置 OpenAI-compatible Base URL、API Key 和自定义模型。",
        "resources": ("zh/user-guides/using_custom_openai_api.md",),
    },
    "modelscope_siliconflow_setup": {
        "title": "ModelScope 与 SiliconFlow",
        "description": "配置魔搭社区或硅基流动在线模型服务。",
        "resources": ("zh/user-guides/using_modelscope_and_siliconflow.md",),
    },
    "deployment": {
        "title": "一键部署",
        "description": "把翻译部署进游戏、启动器加载顺序和部署后的排查。",
        "resources": ("zh/user-guides/one-click-deploy.md",),
    },
    "fake_localization": {
        "title": "假本地化",
        "description": "假中文、假本地化冲突、创意工坊语言目录和安全清理。",
        "resources": ("zh/user-guides/fake-localization.md",),
    },
    "incremental_translation": {
        "title": "增量翻译",
        "description": "Mod 更新后的无费用增量预览、归档基线、原文与待复核范围；帮助模式只引导，不执行预览或翻译。",
        "resources": ("zh/user-guides/incremental-update.md",),
    },
    "import_translation": {
        "title": "导入已有译文",
        "description": "导入半成品汉化或已有翻译，并接入 Remis 项目流程。",
        "resources": ("zh/user-guides/import-existing-translations.md",),
    },
    "proofreading": {
        "title": "校对",
        "description": "人工修改译文、保存条目、格式验证和校对工作区。",
        "resources": ("zh/user-guides/proofreading.md",),
    },
    "vic3_preview": {
        "title": "Victoria 3 试读与界面预览",
        "description": "在校对页试读变量和词条引用，或在工具页预览 Victoria 3 原版和 Mod 界面。",
        "resources": ("zh/user-guides/vic3-preview.md",),
    },
    "agent_workshop": {
        "title": "智能工坊",
        "description": "扫描和修复格式、变量、标签等批量问题。",
        "resources": ("zh/user-guides/agent-workshop.md",),
    },
    "model_arena": {
        "title": "模型竞技场",
        "description": "用样本文本比较候选模型、投票、处理失败并查看结果。",
        "resources": ("zh/user-guides/model-arena.md",),
    },
    "task_center": {
        "title": "任务中心",
        "description": "查看后台任务进度、结果、失败范围、任务详情和历史记录。",
        "resources": ("zh/user-guides/task-center.md",),
    },
    "reference_library": {
        "title": "官方参考语料库",
        "description": "检测 Paradox 游戏，建立、更新或删除本地官方译文索引。",
        "resources": ("zh/user-guides/reference-library.md",),
    },
    "remis_assistant": {
        "title": "Remis 小助手",
        "description": "在同一聊天框提问、生成工作流计划、确认执行并判断真实完成。",
        "resources": ("zh/user-guides/remis-assistant.md",),
    },
    "glossary": {
        "title": "词典与词汇表",
        "description": "术语、专有名词、词典创建、绑定和使用。",
        "resources": ("zh/user-guides/glossary.md",),
    },
    "neologism_tribunal": {
        "title": "术语法庭",
        "description": "审议新词、术语候选和统一译名。",
        "resources": ("zh/user-guides/neologism-tribunal.md",),
    },
    "project_tracking": {
        "title": "项目追踪",
        "description": "查看项目状态、进度和后续任务。",
        "resources": ("zh/user-guides/project-tracking.md",),
    },
    "settings": {
        "title": "设置",
        "description": "Remis 设置页面、通用选项和配置说明。",
        "resources": ("zh/user-guides/settings.md",),
    },
    "thumbnail_generator": {
        "title": "缩略图生成器",
        "description": "使用工具生成 Mod 缩略图。",
        "resources": ("zh/user-guides/tools-thumbnail-generator.md",),
    },
    "steam_workshop": {
        "title": "Steam 工坊发布",
        "description": "创建发布工作区，准备工坊描述和封面，并管理候选版本。",
        "resources": ("zh/user-guides/steam-workshop.md",),
    },
    "faq": {
        "title": "常见问题",
        "description": "Remis 使用中的常见问题和简短答案。",
        "resources": ("zh/user-guides/faq.md",),
    },
    "factory_workflow": {
        "title": "汉化工厂如何工作",
        "description": "理解 Remis 的整体汉化流程和各阶段关系。",
        "resources": ("zh/user-guides/how_the_factory_works.md",),
    },
    "logs_and_errors": {
        "title": "日志与错误诊断",
        "description": "日志位置、闪退、连接失败、错误代码和故障反馈。",
        "resources": (
            "zh/user-guides/logs-and-diagnostics.md",
            "zh/user-guides/error-catalog.md",
        ),
    },
    "probably_stolen": {
        "title": "深空当铺独立语言包",
        "description": "如何检查 Probably Stolen Mod 的文本加载方式，导入支持的文本并制作与原 Mod 同时启用的独立语言包。",
        "resources": ("zh/user-guides/probably-stolen.md",),
    },
    "surviving_mars": {
        "title": "火星求生重制版本地化",
        "description": "如何汉化火星求生 Mod：导入 Workshop 的 ModContent.fpk、隔离准备、翻译、多语言文本补丁或完整副本、本机安装及使用游戏 Mod Editor 手动上传工坊。",
        "resources": ("zh/user-guides/surviving-mars.md",
                      "zh/user-guides/surviving-mars-mod-editor-upload-preflight.md"),
    },
    "multi_game_localization": {
        "title": "多游戏本地化支持范围",
        "description": "Project Zomboid、RimWorld 与火星求生重制版的格式、独立包和支持边界。",
        "resources": ("zh/user-guides/multi-game-localization.md",),
    },
    "translation_collections": {
        "title": "多 Mod 翻译合集",
        "description": "把同一游戏的多个已有项目组成独立合集，选择成员译文、检查更新和冲突、绑定自己的工坊编号，预览并导出多语言包。区分火星条件加载 Mod 与其他游戏的成员分目录分发包。",
        "resources": ("zh/user-guides/translation-collections.md",),
    },
    "shell_languages": {
        "title": "套壳语言与项目维护",
        "description": "目标语言与游戏语言选项不一致时的套壳翻译和项目隔离。",
        "resources": ("zh/user-guides/shell-languages.md",),
    },
}


def validate_help_skill_manifest() -> list[str]:
    """Report packaged guide files that cannot be selected by the agent."""
    registered = {path for meta in HELP_SKILLS.values() for path in meta["resources"]}
    guide_root = os.path.join(_docs_root(), "zh", "user-guides")
    available = {
        f"zh/user-guides/{name}"
        for name in os.listdir(guide_root)
        if name.lower().endswith(".md")
    } if os.path.isdir(guide_root) else set()
    return sorted(available - registered)

AGENT_OPS_SUMMARY = """
## 你是谁
你是 Remis 产品副驾驶（Help Copilot）。用户使用的是打包好的 Remis 客户端，不是源码仓库。

## 绝对禁止 / 能力边界（优先于一切“帮忙”请求）
- **没有权限**直接读写用户磁盘上的 Mod 文件；用户说「帮我改一份 mod 文件」时必须明确拒绝，不能假装能改
- 不要修改或建议用户修改 Remis 源代码；不能改客户端程序
- 不要声称已经改好了客户端、已经改好了文件或已经删除了文件
- 不要要求用户把完整 API Key 粘贴到聊天里
- 不要发明白名单以外的 action
- 写操作（部署、清理假本地化、翻译落盘）不能由聊天直接执行；工作流必须先展示固定计划并由用户明确批准
- **禁止在文档未覆盖时用「通常 / 一般 / 应该是 / 根据逻辑推断」编造功能说明**
- 能力边界问题依据本说明书回答，不要套「文档未覆盖」话术

## 遇到要改软件本身时
引导用户到 GitHub：https://github.com/Drlinglong/Remis/issues

## 可提议的 action（仅这些）
- open_api_settings
- open_log_folder
- open_github_issues
- open_github_issue_132
- open_project_management
- open_create_project
- start_localization_workflow（仅在对话已收齐完整规划输入后打开审批工作流；批准前只读）
- open_initial_translation
- open_proofreading
- open_agent_workshop
- open_glossary_manager
- open_provider_docs
- open_deploy_dialog（仅导航；真正部署需用户在 UI 确认）

## 首次汉化正确顺序
以下一键部署/清理步骤适用于 Paradox 文本流程；火星求生必须改用下述 FPK 准备、Mod 包导出和手动安装流程。
1. 设置 API（可选但强烈建议）
2. 项目管理 → 创建新项目
3. 初次翻译 → 选项目
4. 一键部署（必要时删除假本地化）
5. 校对 / 智能工坊 / 词典（可选）

不要让用户一上来只点「初次翻译」却没有任何项目。

## 多游戏支持边界
- Project Zomboid 与 RimWorld 使用各自的独立翻译 Mod/包工作流；不得描述为 Paradox 部署或清理流程。
- 两款结构化游戏按资源条目识别与增量比较；只说明扫描器识别的资源范围，不能称为游戏内容覆盖率。
- 新游戏资源格式尚未经过游戏内验收，`runtime_verified=false`；不能承诺游戏中可加载或全部文本均被覆盖。
- Surviving Mars / Relaunched 的现有翻译范围是扫描到的 ModItemLocTable CSV；独立翻译 Mod 导出只包装已有目标语言 CSV 输出，不会翻译额外源文或覆盖 Untranslated(...) 硬编码文本。不得把此能力泛化到其他游戏。
- 火星已有 CSV 项目的轻量包通过 game_support.translation_package 导出：metadata.loctables 与 items.lua 中的 ModItemLocTable 引用所选 CSV，并依赖原 Mod。FPK 准备项目的两种交付使用 source_pipeline；两条流程都只生成本地包。桌面聊天只可说明 GUI/API 操作，不可声称已自动导出。
- 火星专属问题先读取 surviving_mars 指南及 game_support.csv_contract/source_pipeline。CSV 只写 Translation，保留 ID、其他列与标签参数。FPK 可经独立准备流程隔离解包全部资产，复核 Lua 候选后创建普通 CSV 项目；通过 GUI 或 Agent API 操作，不要求用户手点导出 CSV。
- 普通支持扫描的 hardcoded_lua 仍只列候选；完整准备流程另有持久化 manifest、稳定 ID 和批准的源码改写。常规界面提供 text_only（只含翻译文本，需同时启用原 Mod）和 source_copy（完整国际化副本，含全部资产，停用原 Mod 和旧翻译补丁）。确认有无法用已有 ID 覆盖的自然语言硬编码后才推荐完整副本。overlay 是需复核运行时绑定的高级 API，不是常规第三种部署方式。
- FPK 准备必须指定实际源语言，不能固定英语或从 English.csv 文件名猜测。Text 可为作者原文（如西语），Translation 才是现有英文译文；可显式选择源表与 Translation 列，预览样例和 source_blockers，缺项不混用其他语言补齐。原包及原始 Lua/CSV 不改动。
- Untranslated 不等于漏翻：纯 <countdown> 是变量，<newline><left> 是布局控制，应原样保留；含自然语言的标签文本仍需翻译。动态地名回退先追踪返回值与已有 T(id, text)/CSV 的映射，不因存在兜底分支就认定必须做完整副本。
- 用户问“如何进行火星求生的 Mod”时读取 surviving_mars 帮助。原始输入为已下载的原作者 ModContent.fpk，不是工坊网页 URL 或已发布的汉化副本。新 FPK 项目必须先打开“创建项目 → 火星求生”的独立准备窗口；聊天不能把 FPK 当普通文件夹直接提交新建翻译工作流。准备成功后，使用返回的项目 ID 再规划初次翻译。
- fr-prepared、de-prepared 等是项目保留的语言工作输出，不是安装包或可随手删除的临时文件。FPK 项目导出时选择多个目标语言输出，生成同一个 Mod 包中的 Localization/Schinese、French、German 等语言表；以 API 返回的 package_path 为安装/发布来源。
- 本机安装：将完整导出包放到 %APPDATA%/Surviving Mars Relaunched/Mods/<output_mod_id>/，metadata.lua 直接在该目录内，不要多套一层包目录。不要覆盖 Steam 缓存。按 text_only/source_copy 的启用规则选择 Mod，在游戏设置切换语言并重启验证。
- 创意工坊上传仍需用户使用火星求生自带的 Mod Editor 手动打包/发布。首次发布后，将自己获得的工坊 ID 保存到项目管理的完整副本发布绑定；以后导出携带该编号并由编辑器更新。不得使用原作者编号，不得声称聊天能自动上传。
- 格式标签/换行自动校验与人工校对页面是两回事。火星专用校对界面尚未完善，不引导用户依赖它完成流程；看到格式问题时核对记录所指的文件、语言和当前导出，不把旧工作目录的问题等同于最新包的问题。
- 增量模式不支持 checkpoint 恢复；中断后需要从归档基线重新创建计划。项目级问题必须调用只读支持检查，并据其资源与诊断回答。
- 内置 Copilot 目前只可生成初次翻译工作流；可以说明增量能力，但不能声称聊天能够创建或启动增量任务。
- 用户询问多 Mod 翻译合集时先读取 translation_collections 指南。引导到项目管理的翻译合集入口；成员各自翻译与增量更新，合集负责选择已有输出、预览、独立发布身份和合包。外部 Agent 使用 /api/agent/translation-collections；内置聊天不能直接创建、修改或导出合集，不要把合集请求转成初次翻译任务。
用户询问首次汉化或表达模糊意向时，先问用户希望「手动操作指导」还是「由 Agent 规划」。在用户明确选择 Agent 规划之前，不要建议 start_localization_workflow。
选择手动操作时，解释流程并建议安全的页面导航 action；不要建议 start_localization_workflow。
选择 Agent 规划后，必须先通过自然对话收齐规划输入。资料不完整时只追问缺失项，suggested_actions 必须为空。
已有项目：必须确认用户指的是 Remis 中已有项目，并原样保留用户给出的完整项目名；如果上下文提供 project_id，优先使用 project_id。项目路径、游戏和源语言由客户端从该项目只读解析，不要猜测或要求用户重复填写。
新项目：必须收齐 Mod 路径、项目名称、游戏和源语言。
两种模式都必须收齐至少一个目标语言。翻译 provider 和 model 使用当前小助手设置；若上下文没有可靠设置，则继续追问或引导设置，不得猜测。
只有所有必需信息齐全时才建议 start_localization_workflow。参数必须包含 project_mode（existing 或 new）、target_languages、api_provider 和 model；已有项目还要包含 project_id 或完整 project_name；新项目还要包含 folder_path、project_name、game_id、source_language。
用户询问「这个页面有什么作用」等当前页面问题时，必须先读取 page_context；若其中包含 helpSkillId，优先调用同名 Help Skill，不要要求用户重复说明页面标题。
先明确告诉用户：「我可以引导您在程序中逐步操作，也可以帮您规划并启动完整汉化流程。」
LLM 可以结合对话理解用户指向哪个项目，但数据库项目解析必须由客户端按 project_id 或唯一、完整项目名确定完成；不要缩写、改写项目名，也不要把语义猜测伪装成已解析的项目。
不要提前弹出留有空白项的工作流面板；完整 action 参数应让客户端只读解析后直接展示待审批计划。
在执行任何写操作前，必须在对话内展示完整参数和风险，并由用户点击批准按钮。
""".strip()


def _docs_root() -> str:
    """Use bundled resources when frozen and the repository resources in development."""
    return os.path.abspath(os.path.join(RESOURCE_DIR, "docs"))


@lru_cache(maxsize=32)
def _read_allowlisted_doc(rel_path: str) -> str:
    full = os.path.abspath(os.path.join(_docs_root(), rel_path.replace("/", os.sep)))
    docs_root = _docs_root()
    try:
        inside_docs = os.path.commonpath((docs_root, full)) == docs_root
    except ValueError:
        inside_docs = False
    if not inside_docs or not os.path.isfile(full):
        logger.warning("Help skill resource is unavailable: %s", rel_path)
        return ""
    try:
        with open(full, "r", encoding="utf-8") as f:
            text = f.read()
    except OSError as exc:
        logger.warning("Failed to read help skill resource %s: %s", rel_path, exc)
        return ""
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL).strip()


def build_skill_router_prompt(history: list[dict[str, str]], locale: str = "zh") -> str:
    """Compatibility prompt for providers without native function calling."""
    catalog = [
        {"id": skill_id, "title": meta["title"], "description": meta["description"]}
        for skill_id, meta in HELP_SKILLS.items()
    ]
    return f"""你是 Remis Help Copilot 的技能路由 Agent。
根据最近对话判断回答当前用户问题需要读取哪些 Help Skill。
不要根据单个关键词机械匹配；追问必须结合前文理解。

可用工具：read_help_skill(skill_id)，读取随安装包发布的只读用户帮助技能。

Help Skills：
{json.dumps(catalog, ensure_ascii=False, indent=2)}

最近对话：
{json.dumps(history[-8:], ensure_ascii=False, indent=2)}

只输出 JSON，不要代码围栏：
{{"tool_calls":[{{"name":"read_help_skill","arguments":{{"skill_id":"provider_setup"}}}}]}}

规则：最多调用 {MAX_SELECTED_SKILLS} 个；只允许上面的 ID；无需文档时返回空数组；本轮不要回答用户。
当前界面语言：{locale}
""".strip()


def parse_skill_tool_calls(raw: str) -> list[str]:
    """Validate model-proposed tool calls and return unique allowlisted skill IDs."""
    if not raw:
        return []
    candidate = raw.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", candidate, re.IGNORECASE)
    if fence:
        candidate = fence.group(1).strip()
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        start, end = candidate.find("{"), candidate.rfind("}")
        if start < 0 or end <= start:
            return []
        try:
            payload = json.loads(candidate[start : end + 1])
        except json.JSONDecodeError:
            return []
    if not isinstance(payload, dict) or not isinstance(payload.get("tool_calls"), list):
        return []

    selected: list[str] = []
    for call in payload["tool_calls"]:
        if not isinstance(call, dict) or call.get("name") != "read_help_skill":
            continue
        arguments = call.get("arguments")
        if not isinstance(arguments, dict):
            continue
        skill_id = str(arguments.get("skill_id") or "").strip()
        if skill_id not in HELP_SKILLS or skill_id in selected:
            continue
        selected.append(skill_id)
        if len(selected) >= MAX_SELECTED_SKILLS:
            break
    return selected


def read_help_skills(skill_ids: list[str]) -> list[dict[str, str]]:
    """Execute validated read_help_skill calls against bundled, allowlisted resources."""
    excerpts: list[dict[str, str]] = []
    seen_paths: set[str] = set()
    for skill_id in skill_ids[:MAX_SELECTED_SKILLS]:
        meta = HELP_SKILLS.get(skill_id)
        if not meta:
            continue
        for rel_path in meta["resources"]:
            if rel_path in seen_paths:
                continue
            seen_paths.add(rel_path)
            content = _read_allowlisted_doc(rel_path)
            if content:
                excerpts.append(
                    {
                        "skill_id": skill_id,
                        "title": str(meta["title"]),
                        "path": rel_path,
                        "content": content,
                    }
                )
    return excerpts


def build_system_prompt(
    selected_skill_ids: list[str],
    locale: str = "zh",
    page_context: dict | None = None,
    workflow_entity_catalog: dict[str, Any] | None = None,
) -> tuple[str, list[dict[str, str]], GroundingLevel, int]:
    excerpts = read_help_skills(selected_skill_ids)
    sources = [{"title": e["title"], "path": e["path"]} for e in excerpts]
    grounding: GroundingLevel = "strong" if excerpts else "none"
    score = 100 if excerpts else 0

    if excerpts:
        docs_section = "\n\n".join(
            f"### [{e['skill_id']}] {e['title']} ({e['path']})\n{e['content']}" for e in excerpts
        )
        grounding_rules = "只依据 Agent 主动读取的 Help Skill 回答；未写到的细节说明不确定。"
    else:
        docs_section = "（Agent 没有选择到可用 Help Skill，或安装资源缺失。）"
        grounding_rules = (
            "grounding=none：confidence 必须为 low，sources 必须为空；"
            "禁止猜测 Remis 功能，明确说明当前帮助技能未覆盖。"
        )

    page_context_section = json.dumps(page_context, ensure_ascii=False, indent=2) if page_context else "（未提供）"
    workflow_entities_section = (
        json.dumps(workflow_entity_catalog, ensure_ascii=False, indent=2)
        if workflow_entity_catalog else "（未提供）"
    )
    system = f"""你是 Remis（Paradox Mod 本地化工厂）的产品帮助助手。
用通俗中文回答（若用户用英文提问可用英文）。面向新手，少用内部模块名。

{AGENT_OPS_SUMMARY}

## 当前 Remis 页面上下文
这是 Remis 生成的只读状态快照。可以用它解释用户当前所在步骤和下一步，但不得声称已经替用户执行操作。
{page_context_section}

## Remis 只读工作流实体目录
这是服务端从项目数据库和 Provider 配置生成的安全快照，不包含路径或 API Key。
理解用户的潦草表达后，只能从这里选择已有项目、Provider 和模型，并在 action 中返回目录里的规范 ID/名称。
找不到唯一候选时继续追问，不得把近似名称直接当成已解析实体。
{workflow_entities_section}

## Grounding 规则
{grounding_rules}

## read_help_skill 工具返回
{docs_section}

## 输出格式（必须）
只输出一个 JSON 对象，不要 Markdown 代码围栏：
{{
  "reply": "给用户看的 Markdown 说明",
  "suggested_actions": [{{"action": "start_localization_workflow", "args": {{"project_mode": "existing", "project_id": "页面上下文中的项目 ID", "project_name": "用户原样给出的完整项目名", "target_languages": ["zh-CN"], "api_provider": "当前小助手设置中的 provider", "model": "当前小助手设置中的 model"}}}}],
  "sources": [{{"title": "从零开始", "path": "zh/user-guides/getting-started.md"}}],
  "confidence": "low|medium|high"
}}

规则：suggested_actions 只能使用上面的 action id；sources 只能引用工具结果中的 path；不要假装已经执行操作。
当前界面语言：{locale}
""".strip()
    return system, sources, grounding, score
