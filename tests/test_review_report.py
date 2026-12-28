from scripts.developer_tools.review_ledger.render import render_report


def _row(**overrides):
    return {
        "id": "finding-1",
        "file": "events/harbor_l_english.yml",
        "key": "harbor.1.desc",
        "occurrence": 1,
        "source": "Unless the port is closed, pay 5 gold.",
        "target": "只有港口关闭时才支付 5 金。",
        "context": "选择港口付款选项时显示。",
        "category": "translation",
        "impact": "high",
        "reason": "关闭条件被反转。",
        "suggestion": "除非港口关闭，否则支付 5 金。",
        "status": "pending",
        "stale": False,
        "decision_reason": "",
        "revision": "2.2",
        "reviewer": "Agent A",
        **overrides,
    }


def test_report_shows_evidence_and_separates_current_and_historical_decisions():
    report = render_report(
        "ANZ",
        "zh-CN",
        [
            _row(category="style", impact="low"),
            _row(status="accepted", decision_reason="核对了付款条件。"),
            _row(category="upstream", status="accepted", stale=True),
            _row(category="format", impact="medium"),
        ],
    )

    assert "目标语言" in report
    assert "风格建议 1 条" in report
    assert "上游问题 1 条" in report
    assert "已接受建议 1 条" in report
    assert "过时待复核** 1 条" in report
    assert "历史状态为**已接受建议**" in report
    assert "修复是否落地需另行核对" in report
    assert report.index("中影响 · 格式或标记问题") < report.index("低影响 · 风格建议")
    assert report.index("## 已记录裁定") < report.index("## 过时待复核")
    for value in (
        "Unless the port is closed, pay 5 gold.",
        "只有港口关闭时才支付 5 金。",
        "选择港口付款选项时显示。",
        "关闭条件被反转。",
        "除非港口关闭，否则支付 5 金。",
        "核对了付款条件。",
        "harbor.1.desc",
        "2.2",
        "Agent A",
    ):
        assert value in report


def test_untrusted_text_is_literal_even_when_it_contains_markup_and_fences():
    body = " `quoted` | <script>alert(1)</script>\n~~~~\n### 注入标题\n$KEY$ [GetName] #bold 文本#!"
    report = render_report(
        "`项目`",
        "zh-CN",
        [_row(source=body, target="", reviewer=body, key="a | b")],
    )

    assert report.count(f"~~~~~\n{body}\n~~~~~") == 2
    assert "**当前记录的译文**\n\n（空文本）" in report
    assert "`` `项目` ``" in report
    assert "` a | b `" in report


def test_empty_report_makes_no_coverage_claim():
    report = render_report("ANZ", "zh-CN", [])

    assert "共 0 条记录" in report
    assert "无法据此判断整包审校覆盖" in report
    assert "当前没有问题记录" in report
    assert "###" not in report



def test_changed_translation_shows_old_evidence_and_previous_decision():
    row = _row(stale=True, observation_revision="earlier", observed_source="old source",
               observed_target="old target", observed_context="old context",
               decision_history=[dict(status="accepted", revision="earlier", decided_at="12:00", reason="prior decision")])
    report = render_report("test", "zh", [row])
    for value in ("old source", "old target", "old context", row["target"], "prior decision", "earlier"):
        assert value in report
