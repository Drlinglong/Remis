import json

import pytest

from scripts.core.services.probably_stolen_entry_contract import validate_response, completeness_issues
from scripts.core.services.probably_stolen_batch_diagnostics import ATTEMPT, apply_request_budget
from scripts.core.translation_output_contract import translation_batch_schema, validate_translation_response, TranslationContractError


def test_reorders_by_identity_and_rejects_bad_ids():
    assert validate_response(json.dumps({"translations": [
        {"id": "b", "text": "B"}, {"id": "a", "text": "A"}]}), ["a", "b"]) == ["A", "B"]
    for rows in ([{"id": "a", "text": "A"}] * 2,
                 [{"id": "a", "text": "A"}, {"id": "c", "text": "B"}],
                 ["A", "B"], [{"id": "a", "text": "A"}]):
        with pytest.raises(TranslationContractError):
            validate_response(json.dumps({"translations": rows}), ["a", "b"])


def test_context_is_scoped_and_removes_all_openai_caps():
    assert translation_batch_schema(1)["properties"]["translations"]["items"] == {"type": "string"}
    token = ATTEMPT.set({"entry_ids": ["a"], "omit_output_limit": True})
    try:
        assert translation_batch_schema(1)["properties"]["translations"]["items"]["type"] == "object"
        assert validate_translation_response('{"translations":[{"id":"a","text":"A"}]}', 1) == ["A"]
        request = apply_request_budget({"max_tokens": 4, "max_completion_tokens": 8,
                                        "extra_body": {"max_output_tokens": 12, "other": True}})
        assert request == {"extra_body": {"other": True}}
    finally:
        ATTEMPT.reset(token)
    assert validate_translation_response('{"translations":["A"]}', 1) == ["A"]
    assert apply_request_budget({"max_tokens": 4}) == {"max_tokens": 4}


@pytest.mark.parametrize("source,target,code", [
    ("老板，联系我。", "老板, melde dich.", "source_script_remaining"),
    ("损失10点。状态为0时维修。", "Verliert 10 Punkte.", "number_missing_or_changed"),
    ("先支付租金。然后领取证书。", "Zahle die Miete.", "possible_sentence_omission"),
    ("金色镶边与维修徽章，见证了持证人从拆装零件到排查复杂故障的本领。", "Komponentenstation", "suspicious_short_translation"),
    ("名称", "", "empty_translation"),
])
def test_completeness_flags_known_regressions(source, target, code):
    assert code in completeness_issues(source, target, "de")


def test_markup_numbers_and_japanese_are_not_false_positives():
    assert completeness_issues("<color=#123456>支付 {0}</color>", "<color=#123456>Zahle {0}</color>", "de") == []
    assert completeness_issues("文档", "文書", "ja") == []
