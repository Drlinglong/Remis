import pytest

from scripts.core.game_adapters.probably_stolen import ProbablyStolenAdapter
from scripts.core.game_adapters.probably_stolen_syntax import validate


@pytest.mark.parametrize("source,target", [
    ("[拒付租金]", "[Miete verweigern]"),
    ("[支付租金（{0}信用点）]", "[Miete zahlen ({0} Credits)]"),
    ("[文档]", "[Dokument]"),
    ("[安装自动售水机（每周租金+150）]", "[Wasserautomat installieren (Wochenmiete +150)]"),
    ("$价格$", "$Preis$"),
    ("#R 警告#! @图标!", "#R Warnung#! @Symbol!"),
    ("<color=#5B9158><b>支付 {0:N2}</b></color>\\n下一步", "<color=#5B9158><b>Zahle {0:N2}</b></color>\\nWeiter"),
    ("{name}：{0} 和 {1}", "{1} und {0}: {name}"),
    ("{{文本}}", "{{Text}}"),
    ("数量 < 5", "Menge < 5"),
])
def test_visible_text_and_real_structure(source, target):
    assert validate(source, target) == []


@pytest.mark.parametrize("source,target,code", [
    ("[支付 {0}]", "[Zahle {1}]", "protected_token_mismatch"),
    ("[支付 {0}]", "[Zahle]", "protected_token_mismatch"),
    ("{0:N2}", "{0}", "protected_token_mismatch"),
    ("{0} {0}", "{0}", "protected_token_mismatch"),
    ("{{文本}}", "{Text}", "protected_token_mismatch"),
    ("<color=#5B9158>文本</color>", "<color=#ffffff>Text</color>", "rich_text_mismatch"),
    ("<b><i>文本</i></b>", "<b><i>Text</b></i>", "rich_text_mismatch"),
    ("[文档]", "Dokument", "display_bracket_mismatch"),
    ("[文档]", "]Dokument[", "display_bracket_mismatch"),
    ("甲\\n乙", "A B", "literal_newline_mismatch"),
    ("甲\\n乙", "A\nB", "physical_multiline"),
])
def test_actual_structure_damage_is_blocked(source, target, code):
    assert code in {issue.code for issue in validate(source, target)}


def test_postprocess_render_and_export_share_rules(tmp_path):
    from scripts.utils.post_process_validator import PostProcessValidator
    from scripts.core.game_adapters.workflow_bridge import write_document
    from scripts.core.services.probably_stolen_export import inspect_overlay
    root = tmp_path / "source"
    root.mkdir()
    (root / "manifest.xml").write_text('<Manifest><ID>syntax.fixture</ID></Manifest>', encoding="utf-8")
    path = root / "zh.csv"
    path.write_text('rent,"[支付租金（{0}信用点）]"\n', encoding="utf-8")
    adapter = ProbablyStolenAdapter()
    document = adapter.parse(path, {"source_root": str(root), "source_mod_id": "syntax.fixture"})
    target = "[Miete zahlen ({0} Credits)]"
    validator = PostProcessValidator()
    assert validator.validate_entry("probably_stolen", "rent", target,
                                    source_value=document.entries[0].value) == []
    output = tmp_path / "output"
    write_document(document, "probably_stolen", [target], output, {"code": "de"})
    assert inspect_overlay(output)["files"] == ["Localization/de.csv"]
    with pytest.raises(ValueError, match="Protected tokens"):
        adapter.render(document, {"rent": "[Miete zahlen]"}, {"code": "de"})


def test_prompts_have_game_specific_rules_and_format_safely():
    from scripts.config.resource_game_prompts import (
        PROBABLY_STOLEN_FORMAT_PROMPT, PROBABLY_STOLEN_SINGLE_PROMPT_TEMPLATE,
        PROJECT_ZOMBOID_FORMAT_PROMPT,
    )
    rendered = PROBABLY_STOLEN_FORMAT_PROMPT.format(chunk_size=1, numbered_list='["[文档]"]')
    assert "{0:N2}" in rendered and "inside square brackets" in rendered
    assert "percent substitution" not in rendered
    assert "percent substitution" in PROJECT_ZOMBOID_FORMAT_PROMPT
    single = PROBABLY_STOLEN_SINGLE_PROMPT_TEMPLATE.format(
        task_description="label", source_lang_name="Chinese", target_lang_name="German", mod_name="Test")
    assert "{0}" in single and "Dollar signs are ordinary text" in single


def test_postprocess_never_suggests_paradox_sanitization(tmp_path, caplog):
    from scripts.core.post_processing_manager import PostProcessingManager
    manager = PostProcessingManager({"id": "probably_stolen"}, str(tmp_path))
    assert manager._sanitize_content("#！[中文] $价格$") == "#！[中文] $价格$"
    with caplog.at_level("INFO"):
        manager._log_validation_levels_explanation()
    assert "Translate all visible text" in caplog.text
    assert "Game crash" not in caplog.text
