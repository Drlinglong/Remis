import pytest
from scripts.core.game_adapters.probably_stolen import ProbablyStolenAdapter
from scripts.core.services.probably_stolen_reuse import eligible_rows, save_seed, load_matches


def doc(rows):
    return {"target_language": "de", "file_id": "fixture", "document_revision": "revision",
            "rows": [{"source_value": source, "final_value": target} for source, target in rows]}


def test_reuse_excludes_fallbacks_and_invalid_values():
    assert eligible_rows([doc([("source", "source"), ("支付10", "Zahle"),
                              ("你好", "Hallo"), ("<b>好</b>", "Gut")])]) == {"你好": "Hallo"}


def test_conflicting_reviewed_translations_are_not_silently_selected():
    with pytest.raises(ValueError, match="Conflicting"):
        eligible_rows([doc([("好", "Gut")]), doc([("好", "Prima")])])


def test_reuse_matches_exact_source_not_position_or_quoted_fixture_keys(tmp_path):
    save_seed(tmp_path, "de", [doc([("你好", "Hallo")])])
    target = ProbablyStolenAdapter().parse_text('new_key,"你好"\nother,"改动"', tmp_path / "zh.csv")
    assert load_matches(tmp_path, target, "de") == {0: "Hallo"}
    assert load_matches(tmp_path, target, "fr") == {}
    changed = ProbablyStolenAdapter().parse_text('new_key,"你好呀"', tmp_path / "zh.csv")
    assert load_matches(tmp_path, changed, "de") == {}


@pytest.mark.asyncio
async def test_review_requires_approval_before_loading_model():
    from scripts.routers.agent_probably_stolen_review import require_project
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as error:
        await require_project("missing", False)
    assert error.value.status_code == 409


def test_reviewed_seed_changes_invalidate_resume_identity(tmp_path):
    from scripts.core.services.probably_stolen_reuse import seed_fingerprint
    assert seed_fingerprint(tmp_path) is None
    save_seed(tmp_path, "de", [doc([("source", "target")])])
    before = seed_fingerprint(tmp_path)
    save_seed(tmp_path, "de", [doc([("source", "corrected")])])
    assert before != seed_fingerprint(tmp_path)
