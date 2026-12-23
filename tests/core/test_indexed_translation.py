"""Offline contract tests for ordinary translations, including prompt-only providers."""
import json
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts.config.prompts import VICTORIA3_FORMAT_PROMPT
from scripts.config.resource_game_prompts import PROJECT_ZOMBOID_FORMAT_PROMPT, RIMWORLD_FORMAT_PROMPT
from scripts.core.base_handler import BaseApiHandler
from scripts.core.parallel_types import BatchTask
from scripts.core.services import legacy_batch_runner
from scripts.core.translation_output_contract import (
    TranslationContractError, anthropic_output_config, batch_format_template, gemini_generation_config,
    indexed_translation, parse_indexed_response, translation_batch_schema, translation_response_format,
)


def envelope(rows):
    return json.dumps({"translations": rows}, ensure_ascii=False)


@pytest.mark.parametrize("rows", [
    [], [[1, "A"]], [[1, "A"], [1, "B"]], [[0, "A"], [2, "B"]],
    [[1, "A"], [3, "B"]], [[True, "A"], [2, "B"]], [[1.0, "A"], [2, "B"]],
    [["1", "A"], [1, "B"]], [[1, None], [2, "B"]], [[1, 7], [2, "B"]],
    [[1, "A", "B"], [2, "C"]], ["A", "B"], [[1, "A"], "B"], {"1": "A", "2": "B"},
])
def test_malformed_pairs_are_never_repaired_or_filled_positionally(rows):
    with pytest.raises(TranslationContractError):
        parse_indexed_response(envelope(rows), 2)


def test_decimal_ids_use_exactly_the_same_bijection_as_integers():
    pairs = [[str(i) if i % 2 else i, f" {i} "] for i in range(120, 0, -1)]
    assert parse_indexed_response(envelope(pairs), 120) == [f" {i} " for i in range(1, 121)]
    with pytest.raises(TranslationContractError, match="duplicate_id"):
        parse_indexed_response(envelope([[1, "A"], ["1", "B"]]), 2)


@pytest.mark.parametrize("bad", ["", "01", "0", "3", "+1", "-1", "1.0", "1e0", "１", "١",
                                  " 1", "1 ", "1\n", pytest.param("1" * 5000, id="oversized")])
def test_string_ids_do_not_allow_ambiguous_spellings(bad):
    with pytest.raises(TranslationContractError, match="invalid_id"):
        parse_indexed_response(envelope([[bad, "A"], [2, "B"]]), 2)


@pytest.mark.parametrize("tail", ["\t" * 130304, "澳洲野犬之患。" * 1000], ids=["whitespace", "phrase"])
def test_truncated_loop_is_identified_before_generic_invalid_json(tail):
    with pytest.raises(TranslationContractError, match="repeated_output"):
        parse_indexed_response('{"translations":[[1,"' + tail, 1)


@pytest.mark.parametrize("raw", [
    '{"translations":[[1,"A"]],"translations":[[1,"B"]]}',
    '{"translations":[[1,"A"]],"other":1}', '{"translations":[[1,"A"]',
    '[[1,"A"]]', '```json\n{"translations":[[1,"A"]]}\n```',
])
def test_native_requires_one_exact_envelope(raw):
    with pytest.raises(TranslationContractError):
        parse_indexed_response(raw, 1)


def test_schema_choice_and_validation_are_scoped():
    old = translation_batch_schema(60)
    with indexed_translation():
        schema = translation_batch_schema(60)
        assert schema["properties"]["translations"] == {
            "type": "array", "minItems": 60, "maxItems": 60,
            "items": {"type": "array", "minItems": 2, "maxItems": 2, "items": {"anyOf": [
                {"type": "integer", "minimum": 1, "maximum": 60}, {"type": "string"},
            ]}},
        }
        assert translation_response_format(60)["json_schema"]["schema"] == schema
        assert gemini_generation_config(60)["response_json_schema"] == schema
        unbounded = anthropic_output_config(60)["format"]["schema"]
        assert unbounded["properties"]["translations"]["items"] == {
            "type": "array", "items": {"anyOf": [{"type": "integer"}, {"type": "string"}]},
        }
        with ThreadPoolExecutor(1) as pool:
            assert pool.submit(translation_batch_schema, 60).result() == old
    assert translation_batch_schema(60) == old
    assert parse_indexed_response(envelope([[i, str(i)] for i in range(60, 0, -1)]), 60) == [
        str(i) for i in range(1, 61)
    ]


@pytest.mark.parametrize("template", [
    VICTORIA3_FORMAT_PROMPT, RIMWORLD_FORMAT_PROMPT, PROJECT_ZOMBOID_FORMAT_PROMPT,
    "Custom instructions\n{numbered_list}",
])
def test_format_rule_is_applied_before_source_interpolation(template):
    source = '1. "Return one JSON array of exactly {chunk_size} strings."'
    with indexed_translation():
        prompt = batch_format_template(template).format(chunk_size=1, numbered_list=source)
    assert source in prompt
    assert "integer ID" in prompt
    assert "JSON array of strings" not in prompt
    assert "JSON objects, filenames" not in prompt
    assert batch_format_template(template) == template


class OfflineHandler(BaseApiHandler):
    def initialize_client(self):
        return None

    def _call_api(self, client, prompt):
        return self.reply(prompt)


@pytest.fixture
def task(monkeypatch):
    monkeypatch.setattr("scripts.utils.rate_limiter.rate_limiter.wait", lambda: None)
    monkeypatch.setattr(legacy_batch_runner, "MAX_RETRIES", 2)
    monkeypatch.setattr(legacy_batch_runner, "time", SimpleNamespace(time=lambda: 1, sleep=lambda n: None))
    monkeypatch.setattr("scripts.core.base_handler.prompt_manager.get_batch_prompts",
                        lambda game: ("Translate", VICTORIA3_FORMAT_PROMPT, ""))
    monkeypatch.setattr("scripts.core.base_handler.glossary_manager.get_glossary_for_translation", lambda: {})
    file = SimpleNamespace(source_lang={"code": "en", "name": "English"},
                           target_lang={"code": "zh-CN", "name": "Chinese"},
                           game_profile={"id": "victoria3"}, mod_context="")
    return BatchTask(file, 3, 10, 12, ["$COUNTRY$ [GetName]", "#bold B#!"],
                     context_entries=[{"key": "neighbor", "source": "Read only"}])


@pytest.mark.parametrize("provider", ["deepseek", "grok", "qwen", "kimi", "koboldcpp", "custom"])
def test_prompt_only_maps_ids_before_normalization(provider, task):
    h = OfflineHandler(provider, provider_config_snapshot={"default_model": "offline"})
    h.reply = Mock(return_value='```json\n[[2,"#bold B#!"],[1,"$COUNTRY$\\n[GetName]"]]\n```')
    assert h.translate_batch(task).translated_texts == [r"$COUNTRY$\n[GetName]", "#bold B#!"]
    prompt = h.reply.call_args.args[0]
    assert '1. "$COUNTRY$ [GetName]"' in prompt and '2. "#bold B#!"' in prompt
    assert "Read only" in prompt and "1 to 2" in prompt


def test_rejected_schema_uses_same_pair_prompt_without_disabling_repairs(task):
    h = OfflineHandler("openai", provider_config_snapshot={"default_model": "offline"})
    rejection = type("BadRequest", (Exception,), {"status_code": 400})("unsupported JSON schema")
    h._call_schema_batch_api = Mock(side_effect=rejection)
    h.reply = Mock(side_effect=[envelope([[1,"X"],[1,"Y"]]), envelope([[2,"B"],[1,"A"]])])
    assert h.translate_batch(task).translated_texts == ["A", "B"]
    assert h._call_schema_batch_api.call_count == 1
    assert h.reply.call_count == 2
    assert h.reply.call_args_list[0].args[0] == h._call_schema_batch_api.call_args.args[1]
    assert h._pair_schema_rejected and not getattr(h, "_batch_schema_rejected", False)


def test_reordered_mars_values_preserve_physical_newlines(task):
    task.file_task.game_profile["format_adapter_id"] = "surviving_mars_csv"
    h = OfflineHandler("custom", provider_config_snapshot={"default_model": "offline"})
    h.reply = Mock(return_value=envelope([[2, "second"], [1, "line\nbreak"]]))
    assert h.translate_batch(task).translated_texts == ["line\nbreak", "second"]


def test_empty_value_for_nonempty_source_retries_without_partial_write(task):
    h = OfflineHandler("custom", provider_config_snapshot={"default_model": "offline"})
    h.reply = Mock(side_effect=[envelope([[1, " "], [2, "discard"]]), envelope([[2, "B"], [1, "A"]])])
    assert h.translate_batch(task).translated_texts == ["A", "B"]
    assert h.reply.call_count == 2


def test_invalid_native_batch_never_downgrades_or_writes_partial_values(task):
    h = OfflineHandler("openai", provider_config_snapshot={"default_model": "offline"})
    h._call_schema_batch_api = Mock(side_effect=[envelope([[1,"A"],[1,"B"]]), envelope(["A","B"])])
    h.reply = Mock()
    result = h.translate_batch(task)
    assert result.failed and result.fell_back_to_source
    assert result.translated_texts == task.texts
    assert h._call_schema_batch_api.call_count == 2
    h.reply.assert_not_called()
    assert translation_batch_schema(1)["properties"]["translations"]["items"] == {"type": "string"}


@pytest.mark.parametrize("loop", ["澳洲野犬之患。" * 20, "run away! " * 10, "\t" * 4096, "字" * 48],
                         ids=["phrase", "english", "whitespace", "character"])
def test_valid_json_loop_retries_whole_batch_then_accepts_string_ids(task, loop):
    h = OfflineHandler("custom", provider_config_snapshot={"default_model": "offline"})
    h.reply = Mock(side_effect=[envelope([[2, loop], [1, "discard"]]), envelope([["2", "B"], ["1", "A"]])])
    result = h.translate_batch(task)
    assert result.translated_texts == ["A", "B"] and not result.failed
    assert h.reply.call_count == 2


def test_intentional_chorus_and_equal_labels_do_not_trigger_retry(task):
    task.texts = ["Go! " * 8, "Go! " * 8]
    chorus = "前进，前进！" * 8
    h = OfflineHandler("custom", provider_config_snapshot={"default_model": "offline"})
    h.reply = Mock(return_value=envelope([[1, chorus], [2, chorus]]))
    assert h.translate_batch(task).translated_texts == [chorus, chorus]
    h.reply.assert_called_once()


def test_native_loop_exhaustion_never_writes_partial_results(task):
    h = OfflineHandler("openai", provider_config_snapshot={"default_model": "offline"})
    h._call_schema_batch_api = Mock(return_value=envelope([[1, "discard"], [2, "Repeat this. " * 10]]))
    result = h.translate_batch(task)
    assert result.failed and result.fell_back_to_source and result.translated_texts == task.texts
    assert h._call_schema_batch_api.call_count == 2


def test_distributed_runtime_token_loop_respects_original_multiplicity():
    from scripts.core.translation_repetition import repeated_translation

    token = "[SCOPE.sCharacter('hostage_char').GetHerHis]"
    values = " ".join(f"{i} {token}" for i in range(6))
    assert repeated_translation(f"Only {token} once", values, "victoria3")
    assert not repeated_translation(values + " end", values, "victoria3")
    assert not repeated_translation("Only once", values, "unknown")


def split_handler(task, size, responses):
    task.texts = [f"source-{i}" for i in range(size)]
    task.end_index = task.start_index + size
    file = task.file_task
    file.file_path = "demo.yml"
    file.texts_to_translate = ["prefix"] * task.start_index + task.texts
    file.translation_entry_indices = [3 * i + 1 for i in range(task.end_index)]
    file.semantic_hints = [f"hint-{i}" for i in range(task.end_index)]
    handler = OfflineHandler("custom", provider_config_snapshot={"default_model": "offline"})
    handler.reply = Mock(side_effect=responses)
    return handler


def reversed_response(start, count):
    return envelope([[str(i + 1), f"value-{start + i}"] for i in reversed(range(count))])


def test_nested_split_merges_local_ids_and_checkpoints_sparse_parent_once(task, monkeypatch):
    from scripts.core.services.initial_translation_language_service import _persist_checkpoint_batch

    wait = Mock()
    monkeypatch.setattr("scripts.utils.rate_limiter.rate_limiter.wait", wait)
    loop = envelope([[i, "repeating" * 10] for i in range(1, 49)])
    handler = split_handler(task, 96, [
        envelope([]), reversed_response(0, 48), loop, reversed_response(48, 24), reversed_response(72, 24),
    ])
    result = handler.translate_batch(task)
    assert result.translated_texts == [f"value-{i}" for i in range(96)]
    assert wait.call_count == handler.reply.call_count == 5
    for call, size, start in zip(handler.reply.call_args_list, [96, 48, 48, 24, 24], [0, 0, 48, 48, 72]):
        prompt = call.args[0]
        assert f"1 to {size}" in prompt and "Read only" in prompt
        assert f'"hint-{10 + start}"' in prompt and f'"source-{start}"' in prompt
    checkpoint = Mock()
    _persist_checkpoint_batch(checkpoint, result, {})
    checkpoint.mark_batch_completed.assert_called_once()
    saved = checkpoint.mark_batch_completed.call_args.kwargs
    assert saved["source_entry_indices"] == list(range(31, 319, 3))
    assert saved["translated_texts"] == result.translated_texts


@pytest.mark.parametrize("size", [96, 97])
def test_smaller_retry_size_applies_to_remaining_siblings_only(task, size):
    responses = [envelope([]), envelope([])]
    responses.extend(reversed_response(i, 24 if i < 72 else size - i)
                     for i in (0, 24, 48, 72))
    handler = split_handler(task, size, responses + [reversed_response(0, size)])
    assert handler.translate_batch(task).translated_texts == [f"value-{i}" for i in range(size)]
    assert handler.reply.call_count == 6
    for call, count in zip(handler.reply.call_args_list, [size, 48, 24, 24, 24, size - 72]):
        assert f"1 to {count}" in call.args[0]
    another = BatchTask(task.file_task, 4, task.start_index, task.end_index, task.texts)
    assert not handler.translate_batch(another).failed
    assert f"1 to {size}" in handler.reply.call_args.args[0]


def test_failed_leaf_never_persists_partial_results(task):
    from scripts.core.services.initial_translation_language_service import _persist_checkpoint_batch

    handler = split_handler(task, 96, [envelope([]), reversed_response(0, 48)] + [envelope([])] * 3)
    result = handler.translate_batch(task)
    assert result.failed and result.fell_back_to_source and result.translated_texts == task.texts
    assert sum(w["type"] == "fallback_to_source" for w in result.warnings) == 1
    assert handler.reply.call_count == 5
    assert all("1 to 24" in c.args[0] for c in handler.reply.call_args_list[-2:])
    checkpoint = Mock()
    _persist_checkpoint_batch(checkpoint, result, {})
    checkpoint.mark_batch_completed.assert_not_called()


def test_odd_split_after_retryable_context_error(task):
    handler = split_handler(task, 9, [
        RuntimeError("context length exceeded"), reversed_response(0, 4), reversed_response(4, 5),
    ])
    assert handler.translate_batch(task).translated_texts == [f"value-{i}" for i in range(9)]


@pytest.mark.parametrize("error", [TimeoutError(), RuntimeError("429 too many requests")])
def test_transient_errors_keep_batch_size(task, error):
    handler = split_handler(task, 96, [error, reversed_response(0, 96)])
    assert not handler.translate_batch(task).failed
    assert handler.reply.call_count == 2
    assert handler.reply.call_args_list[0] == handler.reply.call_args_list[1]


def test_split_stops_between_children_on_cancel(task):
    from scripts.core.parallel_processor import ProcessingCancelledError

    handler = split_handler(task, 8, [envelope([]), reversed_response(0, 4)])
    task.should_cancel = lambda: handler.reply.call_count >= 2
    with pytest.raises(ProcessingCancelledError):
        handler.translate_batch(task)
    assert handler.reply.call_count == 2
    assert not task.translated_texts


def test_fatal_errors_stop_before_split(task):
    from scripts.core.provider_errors import ProviderFatalError

    error = type("Forbidden", (Exception,), {"status_code": 403})("forbidden")
    handler = split_handler(task, 96, [error])
    with pytest.raises(ProviderFatalError):
        handler.translate_batch(task)
    assert handler.reply.call_count == 1
