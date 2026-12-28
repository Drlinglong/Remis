"""Render review ledger snapshots as a human-readable Markdown report."""

import re
from collections import Counter


_CATEGORIES = {
    "translation": "翻译问题",
    "format": "格式或标记问题",
    "upstream": "上游问题",
    "uncertain": "证据不足",
    "style": "风格建议",
}
_IMPACTS = {"high": "高影响", "medium": "中影响", "low": "低影响"}
_STATUSES = {
    "pending": "待裁定",
    "accepted": "已接受建议",
    "dismissed": "已驳回",
    "deferred": "已暂缓",
}
_IMPACT_ORDER = {impact: index for index, impact in enumerate(_IMPACTS)}


def _literal_block(value: str) -> str:
    """Keep arbitrary text literal, including lines resembling closing fences."""
    if value == "":
        return "（空文本）"
    longest_run = max((len(run) for run in re.findall(r"~+", value)), default=0)
    fence = "~" * max(3, longest_run + 1)
    return f"{fence}\n{value}\n{fence}"


def _metadata(label: str, value: object) -> str:
    text = str(value)
    if not text or "\n" in text or "\r" in text or text.isspace():
        return f"- **{label}**\n\n{_literal_block(text)}\n"
    longest_run = max((len(run) for run in re.findall(r"`+", text)), default=0)
    delimiter = "`" * (longest_run + 1)
    return f"- **{label}** {delimiter} {text} {delimiter}"


def _count_by_label(counts: Counter, labels: dict[str, str]) -> str:
    return "，".join(f"{label} {counts[key]} 条" for key, label in labels.items())


def _summary(rows: list[dict]) -> list[str]:
    categories = Counter(row["category"] for row in rows)
    impacts = Counter(row["impact"] for row in rows)
    current_statuses = Counter(row["status"] for row in rows if not row["stale"])
    stale_count = len(rows) - current_statuses.total()
    return [
        "## 摘要",
        "",
        f"共 {len(rows)} 条记录。报告范围由记录来源决定，无法据此判断整包审校覆盖。",
        "",
        f"- **优先级** {_count_by_label(impacts, _IMPACTS)}。",
        f"- **分类** {_count_by_label(categories, _CATEGORIES)}。",
        f"- **当前裁定** {_count_by_label(current_statuses, _STATUSES)}。",
        f"- **过时待复核** {stale_count} 条，历史裁定列在对应记录中。",
        "",
        "上游问题涉及源文或游戏内容。风格建议供维护者选择。接受建议只记录裁定，修复是否落地需另行核对。",
    ]


def _finding(row: dict, number: int) -> list[str]:
    impact = _IMPACTS[row["impact"]]
    category = _CATEGORIES[row["category"]]
    status = _STATUSES[row["status"]]
    if row["stale"]:
        display_status = "过时待复核"
        decision = (f"历史状态为**{status}**。" if row["status"] != "pending" else "旧建议已过时。")
        decision += "请按当前版本重新核对。"
    else:
        display_status = status
        decision = f"当前状态为**{status}**。"
    lines = [
        f"### {number}. {impact} · {category} · {display_status}",
        "",
        _metadata("问题 ID", row["id"]),
        _metadata("文件", row["file"]),
        _metadata("本地化键", row["key"]),
        _metadata("同键出现序号", row["occurrence"]),
        _metadata("记录版本", row["revision"]),
        _metadata("审校者", row["reviewer"]),
    ]
    if row["stale"] and "observed_target" in row:
        lines.extend(("", _metadata("提出建议时的版本", row["observation_revision"])))
        for label, field in (("原文", "source"), ("译文", "target"), ("上下文", "context")):
            old = row["observed_" + field]
            if old != row[field]:
                lines.extend(("", f"**提出建议时的{label}**", "", _literal_block(old)))
    for label, field in (
        ("原文", "source"),
        ("当前记录的译文", "target"),
        ("上下文依据", "context"),
        ("Agent 判断的问题原因", "reason"),
        ("Agent 建议", "suggestion"),
    ):
        lines.extend(("", f"**{label}**", "", _literal_block(row[field])))
    lines.extend(("", "**裁定**", "", decision))
    if row["decision_reason"]:
        lines.extend(("", "**裁定理由**", "", _literal_block(row["decision_reason"])))
    origins = row.get("origins", [])
    if len(origins) > 1:
        lines.extend(("", "**历次建议来源**", ""))
        for origin in origins:
            lines.append(_metadata("版本及审校者", f'{origin["revision"]} · {origin["reviewer"]}'))
            if origin['suggestion'] != row['suggestion']:
                lines.extend(("", _literal_block(origin["suggestion"]), ""))
    history = row.get("decision_history", [])
    if history and (row["stale"] or len(history) > 1 or row["status"] == "pending"):
        lines.extend(("", "**历次裁定**", ""))
        for item in history:
            lines.extend((_metadata(_STATUSES[item["status"]], f'{item["revision"]} · {item["decided_at"]}'),
                          "", _literal_block(item["reason"]), ""))
    return lines


def render_report(project: str, locale: str, rows: list[dict]) -> str:
    """Render validated ledger rows without changing the ledger or translations."""
    lines = [
        "# 翻译审校报告",
        "",
        _metadata("项目", project),
        _metadata("目标语言", locale),
        "",
        *_summary(rows),
    ]
    if not rows:
        lines.extend(("", "当前没有问题记录。"))
        return "\n".join(lines) + "\n"

    ordered_rows = sorted(rows, key=lambda row: _IMPACT_ORDER[row["impact"]])
    groups = (
        ("待裁定", [row for row in ordered_rows if not row["stale"] and row["status"] == "pending"]),
        ("已记录裁定", [row for row in ordered_rows if not row["stale"] and row["status"] != "pending"]),
        ("过时待复核", [row for row in ordered_rows if row["stale"]]),
    )
    number = 1
    for title, group in groups:
        if not group:
            continue
        lines.extend(("", f"## {title}"))
        for row in group:
            lines.extend(("", *_finding(row, number)))
            number += 1
    return "\n".join(lines) + "\n"
