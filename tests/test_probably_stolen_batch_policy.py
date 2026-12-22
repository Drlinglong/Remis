import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.core.parallel_types import BatchTask, FileTask
from scripts.core.parallel_processor import ParallelProcessor, ProcessingCancelledError
from scripts.core.openai_handler import OpenAIHandler
from scripts.core.provider_errors import ProviderFatalError
from scripts.core.services import probably_stolen_batch_policy as policy
from scripts.core.services import probably_stolen_batch_diagnostics as evidence
from scripts.core.services.probably_stolen_batch_runner import translate_batch
from scripts.core.services.initial_translation_snapshot_service import calculate_total_batches, get_chunk_size_for_provider


def file_task(tmp_path, texts, game="probably_stolen"):
    return FileTask(filename="zh.csv", root=str(tmp_path), original_lines=[], texts_to_translate=texts,
        key_map={}, is_custom_loc=False, target_lang={"code": "de", "name": "Deutsch"},
        source_lang={"code": "zh-CN", "name": "Chinese"}, game_profile={"id": game}, mod_context="",
        provider_name="openai", output_folder_name="fixture", source_dir=str(tmp_path),
        dest_dir=str(tmp_path), client=None, mod_name="fixture", file_path="Localization/zh.csv")


def task(tmp_path, texts):
    return BatchTask(file_task(tmp_path, texts), 0, 0, len(texts), texts)


@pytest.fixture(autouse=True)
def no_paid_calls(monkeypatch):
    from scripts.utils.rate_limiter import rate_limiter
    monkeypatch.setattr(rate_limiter, "wait", lambda: None)


def handler(call):
    item = object.__new__(OpenAIHandler)
    item.provider_name = "openai"
    item.model_id = "fixture-model"
    item.client = None
    item._build_prompt = lambda task: json.dumps(task.texts, ensure_ascii=False)
    item._reasoning_request_parameters = lambda: {"reasoning_effort": "high"}
    item._call_batch_api = lambda client, prompt, count: call(json.loads(prompt), count)
    return item


def response(values):
    ids = (evidence.ATTEMPT.get() or {}).get("entry_ids")
    rows = [{"id": key, "text": value} for key, value in zip(ids, values)] if ids else values
    return json.dumps({"translations": rows}, ensure_ascii=False)


def attempts(tmp_path):
    return [json.loads(p.read_text(encoding="utf-8")) for p in tmp_path.rglob("attempt-*.json")]


def test_count_and_token_limits_preserve_order_and_tokens(tmp_path):
    texts = [f"名称{i} {{0}} <b>$NAME$</b>" for i in range(300)]
    ranges = policy.spans(texts, 999, {"id": "probably_stolen"})
    assert [text for start, end in ranges for text in texts[start:end]] == texts
    assert all(end - start <= 60 and policy.source_tokens(texts[start:end]) <= 1000 for start, end in ranges)
    assert policy.spans(texts, 40, {"id": "victoria3"}) == [(i, min(i + 40, 300)) for i in range(0, 300, 40)]
    assert get_chunk_size_for_provider("openai", game_profile={"id": "probably_stolen"}) == 60
    assert policy.spans(["短"] * 121, 120, {"id": "probably_stolen"}) == [(0, 60), (60, 120), (120, 121)]
    assert get_chunk_size_for_provider("openai", game_profile={"id": "victoria3"}) == 96
    assert get_chunk_size_for_provider("openai", 12, {"id": "probably_stolen"}) == 12
    assert get_chunk_size_for_provider("openai", 120, {"id": "probably_stolen"}) == 60


def test_streaming_and_eager_use_same_variable_ranges(tmp_path):
    texts = ["短标签"] * 125 + ["长文本" * 100] * 6
    file = file_task(tmp_path, texts)
    processor = ParallelProcessor(max_workers=2)
    eager = processor._create_batch_tasks([file])
    expected = policy.spans(texts, 120, file.game_profile)
    assert [(b.start_index, b.end_index) for b in eager] == expected
    seen = []
    def translate(batch):
        seen.append((batch.start_index, batch.end_index))
        batch.translated_texts = list(batch.texts)
        return batch
    results = list(processor.process_files_stream(iter([file]), translate))
    assert sorted(seen) == expected
    assert results[0][1] == texts
    assert calculate_total_batches([{"texts_to_translate": texts}], 120, file.game_profile) == len(expected)


def test_split_recovers_order_and_records_count_failure(tmp_path):
    calls = []
    def call(values, count):
        calls.append(values)
        return response([] if count > 2 else ["DE:" + value for value in values])
    result = translate_batch(handler(call), task(tmp_path, ["a", "b", "c", "d"]))
    assert result.translated_texts == ["DE:a", "DE:b", "DE:c", "DE:d"]
    assert not result.failed and len(calls) == 3
    failed = next(r for r in attempts(tmp_path) if r["status"] == "failed")
    assert failed["code"] == "entry_validation_failed" and failed["expected_count"] == 4 and failed["actual_count"] == 0


def test_partial_children_survive_restart_without_repeating_success(tmp_path):
    calls = []
    def call(values, count):
        calls.append(list(values))
        return response([] if "bad" in values else ["DE:" + value for value in values])
    texts = ["a", "b", "bad", "d"]
    first = translate_batch(handler(call), task(tmp_path, texts))
    assert first.failed and first.translated_texts is None and not first.fell_back_to_source
    calls.clear()
    second = translate_batch(handler(lambda values, count: calls.append(values) or response(["DE:" + v for v in values])), task(tmp_path, texts))
    assert second.translated_texts == ["DE:a", "DE:b", "DE:bad", "DE:d"]
    assert calls == [["bad"]]


def test_split_depth_is_bounded(tmp_path):
    calls = []
    result = translate_batch(handler(lambda v, n: calls.append(n) or response([])), task(tmp_path, ["x"] * 120))
    assert result.failed and len(calls) <= 2 ** (policy.MAX_SPLIT_DEPTH + 1) - 1


def test_oversized_singleton_is_not_truncated_or_sent(tmp_path):
    texts = ["原文{0}" * 2000]
    result = translate_batch(handler(lambda *args: pytest.fail("must not call provider")), task(tmp_path, texts))
    assert result.failed and result.texts == texts
    assert attempts(tmp_path)[0]["code"] == "input_budget_exceeded"


def test_full_prompt_budget_splits_before_sending(tmp_path):
    calls = []
    item = handler(lambda v, n: calls.append(n) or response(["DE"] * n))
    # Budget the whole prompt, even when source strings alone fit.
    item._build_prompt = lambda b: json.dumps(b.texts) + " " * (len(b.texts) * 5000)
    item._call_batch_api = lambda client, prompt, count: calls.append(count) or response(["DE"] * count)
    result = translate_batch(item, task(tmp_path, ["a", "b", "c", "d"]))
    assert not result.failed and calls == [2, 2]


def test_fatal_error_never_splits_or_retries_and_is_sanitized(tmp_path):
    calls = []
    def fail(*args):
        calls.append(1)
        raise ProviderFatalError("private-provider-body", provider="openai", status_code=401)
    with pytest.raises(ProviderFatalError) as raised:
        translate_batch(handler(fail), task(tmp_path, ["a", "b"]))
    assert "private-provider-body" not in str(raised.value)
    assert len(calls) == 1 and attempts(tmp_path)[0]["code"] == "provider_fatal"


def test_cancellation_stops_between_split_children(tmp_path):
    calls = []
    batch = task(tmp_path, ["a", "b", "c", "d"])
    batch.should_cancel = lambda: len(calls) >= 2
    with pytest.raises(ProcessingCancelledError):
        translate_batch(handler(lambda v, n: calls.append(v) or response([] if n > 2 else ["DE"] * n)), batch)
    assert len(calls) == 2


def test_response_metadata_is_bounded_and_thread_local(tmp_path):
    def run(index):
        batch = task(tmp_path, [str(index)])
        batch.batch_index = index
        def call(values, count):
            raw = "x" * 20000
            evidence.capture_response({"choices": [{"finish_reason": "length", "message": {"content": raw}}],
                "usage": {"prompt_tokens": index, "completion_tokens": 10, "completion_tokens_details": {"reasoning_tokens": 8}}})
            raise ValueError("do-not-log-exception-body")
        return translate_batch(handler(call), batch)
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert all(result.failed for result in pool.map(run, range(4)))
    records = attempts(tmp_path)
    assert len(records) == 4
    for record in records:
        assert record["usage"]["prompt_tokens"] == record["batch_index"]
        assert record["usage"]["reasoning_tokens"] == 8
        assert record["finish_reason"] == "length" and record["code"] == "output_truncated"
        assert record["raw_response_truncated"] and len(record["raw_response"]) == evidence.RAW_LIMIT
        assert "do-not-log-exception-body" not in json.dumps(record)


def test_openai_budget_only_changes_inside_probably_stolen_attempt():
    item = handler(lambda *args: None)
    assert item._apply_reasoning_to_openai_kwargs({"max_completion_tokens": 4000})["max_completion_tokens"] == 4000
    token = evidence.ATTEMPT.set({"output_budget": 8192})
    try:
        assert item._apply_reasoning_to_openai_kwargs({"max_completion_tokens": 4000})["max_completion_tokens"] == 8192
    finally:
        evidence.ATTEMPT.reset(token)


def test_real_openai_handler_uses_local_ids_and_records_usage_without_network(tmp_path, monkeypatch):
    import scripts.core.base_handler as base
    from scripts.app_settings import GAME_PROFILES_BY_ID
    from scripts.core.prompt_manager import config_manager
    sent = []
    raw = '{"translations":[{"id":"2","text":"Morgen"},{"id":"1","text":"Gut"}]}'
    data = {"choices": [{"finish_reason": "stop", "message": {"content": raw}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 9, "total_tokens": 21}}
    reply = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=raw))],
                            usage=data["usage"], model="fixture", model_dump=lambda: data)
    item = handler(lambda *args: None)
    item.get_provider_config = lambda: {"default_model": "fixture"}
    monkeypatch.setattr(config_manager, "_load_user_config", lambda: {})
    item.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: sent.append(kw) or reply)))
    monkeypatch.setattr(base.glossary_manager, "extract_relevant_terms", lambda *args: [])
    del item._call_batch_api
    del item._build_prompt
    batch = task(tmp_path, ["好", "早"])
    batch.file_task.game_profile = GAME_PROFILES_BY_ID["probably_stolen"]
    batch.start_index, batch.end_index = 100, 102
    result = translate_batch(item, batch)
    assert result.translated_texts == ["Gut", "Morgen"]
    assert sent[0]["messages"][-1]["content"].endswith('[{"id":"1","text":"好"},{"id":"2","text":"早"}]')
    properties = sent[0]["response_format"]["json_schema"]["schema"]["properties"]
    assert properties["translations"]["items"]["properties"]["id"]["enum"] == ["1", "2"]
    assert "max_completion_tokens" not in sent[0] and "max_tokens" not in sent[0]
    record = attempts(tmp_path)[0]
    assert record["usage"]["total_tokens"] == 21 and record["finish_reason"] == "stop"
    assert "raw_response" not in record


def test_refusal_does_not_expand_request_tree(tmp_path):
    def call(*args):
        evidence.capture_response({"choices": [{"message": {"content": None, "refusal": "no"}, "finish_reason": "stop"}]})
        raise ValueError("empty")
    result = translate_batch(handler(call), task(tmp_path, ["a", "b"]))
    assert result.failed and len(attempts(tmp_path)) == 1
    assert attempts(tmp_path)[0]["code"] == "provider_refusal"


def test_incomplete_translation_never_enters_success_cache(tmp_path):
    result = translate_batch(handler(lambda *args: response(["Zahle 10."])),
                             task(tmp_path, ["支付10点。状态为0时维修。 "]))
    assert result.failed and result.translated_texts is None
    assert not list(tmp_path.rglob("accepted-*.json"))
    assert attempts(tmp_path)[0]["code"] == "entry_validation_failed"
    assert len(attempts(tmp_path)) == 2


def test_wrong_glossary_term_is_not_cached_or_blindly_retried(tmp_path):
    batch = task(tmp_path, ["150信用点"])
    batch.terminology_constraints = [{"source":"信用点", "targets":["Credits"], "term_id":"currency"}]
    result = translate_batch(handler(lambda *args: response(["150 Kreditpunkte"])), batch)
    assert result.failed and not list(tmp_path.rglob("accepted-*.json"))
    records = attempts(tmp_path)
    assert len(records) == 2 and records[0]["code"] == "entry_validation_failed"


def test_transient_errors_retry_twice_without_splitting(tmp_path, monkeypatch):
    import scripts.core.services.probably_stolen_batch_runner as runner
    monkeypatch.setattr(runner.time, "sleep", lambda _: None)
    calls = []
    def call(*args):
        calls.append(1)
        raise TimeoutError("private transport detail")
    result = translate_batch(handler(call), task(tmp_path, ["a", "b"]))
    assert result.failed and len(calls) == 2
    assert not list(tmp_path.rglob("split-*.json"))


def test_other_games_dispatch_to_unchanged_legacy_runner(tmp_path, monkeypatch):
    from scripts.core.base_handler import BaseApiHandler
    from scripts.core.services import legacy_batch_runner
    calls = []
    monkeypatch.setattr(legacy_batch_runner, "translate_batch", lambda h, b: calls.append(b) or b)
    batch = task(tmp_path, ["text"])
    batch.file_task.game_profile = {"id": "victoria3"}
    assert BaseApiHandler.translate_batch(handler(None), batch) is batch
    assert calls == [batch]


def test_compact_prompt_preserves_scopes_and_semantic_tokens(tmp_path, monkeypatch):
    import scripts.core.base_handler as base
    from scripts.app_settings import GAME_PROFILES_BY_ID
    from scripts.core.prompt_manager import config_manager
    item = object.__new__(OpenAIHandler)
    item.model_id = "fixture"
    item.get_provider_config = lambda: {}
    monkeypatch.setattr(config_manager, "_load_user_config", lambda: {})
    batch = task(tmp_path, ["<b>$NAME$</b> {0} [Scope.Test]\\n你好"])
    batch.file_task.game_profile = GAME_PROFILES_BY_ID["probably_stolen"]
    terms = [{"translations": {"zh-CN": "电源", "de": "Netzteil"}, "metadata": {"remarks": "computer hardware only"}}] * 3
    monkeypatch.setattr(base.glossary_manager, "extract_relevant_terms", lambda *args: terms)
    prompt = item._build_prompt(batch)
    assert "computer hardware only" in prompt and "Netzteil" in prompt
    assert prompt.count("Use glossary targets") == 1 and "Scope: use the target" not in prompt
    assert [row["text"] for row in json.loads(prompt.split("Source JSON strings:\n")[1])] == batch.texts
    batch.retry_guidance = "Preserve each source numeral in digit form."
    retry_prompt = item._build_prompt(batch)
    assert batch.retry_guidance in retry_prompt
    assert [row["text"] for row in json.loads(retry_prompt.split("Source JSON strings:\n")[1])] == batch.texts


def test_previous_cache_key_preserves_paid_results_with_custom_format(tmp_path, monkeypatch):
    import scripts.core.base_handler as base
    from scripts.app_settings import GAME_PROFILES_BY_ID
    from scripts.core.prompt_manager import config_manager

    batch = task(tmp_path, ['Say "hi"\\n[B]'])
    batch.file_task.game_profile = GAME_PROFILES_BY_ID["probably_stolen"]
    batch.start_index, batch.end_index = 17, 18
    item = handler(lambda *args: pytest.fail("must reuse the previously paid result"))
    del item._build_prompt
    item.get_provider_config = lambda: {"prompt_prefix": "Translate carefully"}
    monkeypatch.setattr(base.glossary_manager, "extract_relevant_terms", lambda *args: [])
    config = {"format_prompt_overrides": {"probably_stolen": "Custom rules\n{numbered_list}"}}
    reads = []

    def load_config():
        reads.append(1)
        return config

    monkeypatch.setattr(config_manager, "_load_user_config", load_config)
    prompt = item._build_prompt(batch)
    assert len(reads) == 1
    assert prompt.count('"id":"1"') == 2
    previous_prompt = prompt.replace('"id":"1"', '"id":"e17"')
    evidence.save_result(batch, evidence.cache_key(item, previous_prompt), ['Sag "hallo"\\n[B]'])

    assert translate_batch(item, batch).translated_texts == ['Sag "hallo"\\n[B]']
