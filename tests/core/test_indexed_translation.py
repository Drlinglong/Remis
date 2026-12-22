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
    [["1", "A"], [2, "B"]], [[1, None], [2, "B"]], [[1, 7], [2, "B"]],
    [[1, "A", "B"], [2, "C"]], ["A", "B"], [[1, "A"], "B"], {"1": "A", "2": "B"},
])
def test_malformed_pairs_are_never_repaired_or_filled_positionally(rows):
    with pytest.raises(TranslationContractError):
        parse_indexed_response(envelope(rows), 2)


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
