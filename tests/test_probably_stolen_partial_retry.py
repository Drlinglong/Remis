import json

import pytest

from tests.test_probably_stolen_batch_policy import handler, task, response, attempts, no_paid_calls
from scripts.core.services.probably_stolen_batch_runner import translate_batch
from scripts.core.parallel_processor import ProcessingCancelledError


def test_only_invalid_entries_are_retried_in_original_order(tmp_path):
    calls = []
    def call(texts, count):
        calls.append(texts)
        return response(["A", "", "C", ""] if len(calls) == 1 else ["Fixed"] * count)
    result = translate_batch(handler(call), task(tmp_path, ["a", "b", "c", "d"]))
    assert result.translated_texts == ["A", "Fixed", "C", "Fixed"]
    assert calls == [["a", "b", "c", "d"], ["b"], ["d"]]
    calls.clear()
    assert translate_batch(handler(call), task(tmp_path, ["a", "b", "c", "d"])).translated_texts == result.translated_texts
    assert calls == []


def test_retry_instructions_only_apply_to_failed_children(tmp_path):
    from scripts.core.services.probably_stolen_partial_results import retry_missing
    seen = []
    batch = task(tmp_path, ["good", "bad"])
    def translate(item, child, depth):
        seen.append(child)
        return ["Fixed"]
    assert retry_missing(None, batch, "test", ["Good", None], 0, translate) == ["Good", "Fixed"]
    assert seen[0].texts == ["bad"]
    assert "digit form" in seen[0].retry_guidance
    assert not getattr(batch, "retry_guidance", None)


def test_cancelled_partial_batch_resumes_without_paying_for_good_entries(tmp_path):
    calls = []
    batch = task(tmp_path, ["a", "b", "c"])
    batch.should_cancel = lambda: bool(calls)
    def first(texts, count):
        calls.append(texts)
        return response(["A", "", "C"])
    with pytest.raises(ProcessingCancelledError):
        translate_batch(handler(first), batch)
    calls.clear()
    result = translate_batch(handler(lambda texts, count: calls.append(texts) or response(["B"])),
                             task(tmp_path, ["a", "b", "c"]))
    assert result.translated_texts == ["A", "B", "C"]
    assert calls == [["b"]]


def test_failed_repair_retains_good_entries_across_restart(tmp_path):
    calls = []
    def first(texts, count):
        calls.append(texts)
        return response(["A", ""] if count == 2 else [""])
    assert translate_batch(handler(first), task(tmp_path, ["a", "b"])).failed
    assert calls == [["a", "b"], ["b"], ["b"]]
    calls.clear()
    result = translate_batch(handler(lambda texts, count: calls.append(texts) or response(["B"])), task(tmp_path, ["a", "b"]))
    assert result.translated_texts == ["A", "B"] and calls == [["b"]]


def test_duplicate_and_missing_ids_do_not_discard_unambiguous_rows(tmp_path):
    calls = []
    def call(texts, count):
        calls.append(texts)
        if len(calls) == 1:
            return json.dumps({"translations": [
                {"id": "2", "text": "Wrong"}, {"id": "2", "text": "Ambiguous"},
                {"id": "outside", "text": "Ignore"}, {"id": "1", "text": "A"}]})
        return response(["B", "C"])
    result = translate_batch(handler(call), task(tmp_path, ["a", "b", "c"]))
    assert result.translated_texts == ["A", "B", "C"] and calls == [["a", "b", "c"], ["b", "c"]]


def test_numeric_legacy_and_padded_ids_are_not_coerced(tmp_path):
    from scripts.core.services.probably_stolen_partial_results import validate_entries

    raw = ('{"translations":[{"id":1,"text":"Wrong"},{"id":"e0","text":"Wrong"},'
           '{"id":"03","text":"Wrong"},{"id":"2","text":"Right"}]}')
    assert validate_entries(raw, task(tmp_path, ["a", "b", "c"]), {}) == [None, "Right", None]


def test_duplicate_json_id_fields_are_not_collapsed(tmp_path):
    from scripts.core.services.probably_stolen_partial_results import validate_entries
    from scripts.core.translation_output_contract import TranslationContractError

    raw = '{"translations":[{"id":"2","id":"1","text":"Wrong"},{"id":"2","text":"Right"}]}'
    with pytest.raises(TranslationContractError, match="Duplicate field"):
        validate_entries(raw, task(tmp_path, ["a", "b"]), {})


def test_changed_prompt_does_not_reuse_partial_results(tmp_path):
    translate_batch(handler(lambda texts, count: response(["A", ""] if count == 2 else [""])), task(tmp_path, ["a", "b"]))
    calls = []
    result = translate_batch(handler(lambda texts, count: calls.append(texts) or response(["New"] * count)), task(tmp_path, ["a", "changed"]))
    assert result.translated_texts == ["New", "New"] and calls == [["a", "changed"]]


def test_real_schema_dispatch_keeps_partial_response_for_entry_validation(tmp_path):
    from scripts.core.translation_output_contract import call_batch_with_contract
    item = handler(None)
    calls = []
    def schema_call(client, prompt, count):
        calls.append(count)
        return response(["A"] if count == 2 else ["B"])
    item._call_schema_batch_api = schema_call
    item._call_batch_api = lambda client, prompt, count: call_batch_with_contract(item, client, prompt, count)
    result = translate_batch(item, task(tmp_path, ["a", "b"]))
    assert result.translated_texts == ["A", "B"] and calls == [2, 1]


@pytest.mark.parametrize("source,bad,good,terms", [
    ("<b>Label</b>", "Label", "<b>Etikett</b>", []),
    ("Pay 150", "Zahle", "Zahle 150", []),
    ("150信用点", "150 Kreditpunkte", "150 Credits", [{"source": "信用点", "targets": ["Credits"]}]),
])
def test_syntax_completeness_and_terminology_failures_retry_only_the_bad_entry(tmp_path, source, bad, good, terms):
    calls = []
    batch = task(tmp_path, ["good", source])
    batch.terminology_constraints = terms
    def call(texts, count):
        calls.append(texts)
        return response(["Gut", bad] if count == 2 else [good])
    result = translate_batch(handler(call), batch)
    assert result.translated_texts == ["Gut", good]
    assert calls == [["good", source], [source]]
