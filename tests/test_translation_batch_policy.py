import json

import pytest

from scripts.core.parallel_processor import ParallelProcessor
from scripts.core.parallel_types import FileTask
from scripts.core.services.initial_translation_snapshot_service import calculate_total_batches
from scripts.core.services.translation_batch_policy import (
    SOURCE_BUDGET, estimate_source_tokens, file_spans, get_chunk_size_for_provider, spans,
)
from scripts.core.translation_output_contract import parse_indexed_response


def task_for(texts, provider="openai"):
    indices = [3 * i + 1 for i in range(len(texts))]
    return FileTask(
        filename="example.yml", root=".", original_lines=[], texts_to_translate=texts,
        key_map={}, is_custom_loc=False, target_lang={"code": "en"}, source_lang={"code": "zh-CN"},
        game_profile={"id": "victoria3"}, mod_context="", provider_name=provider,
        output_folder_name="out", source_dir=".", dest_dir=".", client=None, mod_name="Test",
        translation_entry_indices=indices,
        source_entries=[{"key": str(i), "source": f"source {i}"} for i in range(len(texts) * 3)],
    )


@pytest.mark.parametrize("provider,limit", [
    ("openai", 96), ("openrouter", 96), ("custom-cloud", 96), ("ollama", 20),
    ("basalt", 10), ("lm_studio", 10), ("vllm", 10),
])
def test_auto_and_explicit_caps(provider, limit):
    task = task_for(["Sion"] * 121, provider)
    assert get_chunk_size_for_provider(provider, None, task.game_profile) == limit
    assert file_spans(task, None)[0] == (0, limit)
    assert file_spans(task, 120) == [(0, 120), (120, 121)]
    assert file_spans(task, 5)[0] == (0, 5)


def test_weighted_cost_handles_syntax_and_languages():
    assert estimate_source_tokens("abcd") == 6
    assert estimate_source_tokens("维多利亚") == 9
    assert estimate_source_tokens("$KEY$ [SCOPE]") > estimate_source_tokens("a" * 13)
    assert estimate_source_tokens('"\\\n\t') > estimate_source_tokens("abcd")


def test_exact_fit_empty_and_oversize():
    half = "文" * (SOURCE_BUDGET // 2 - 5)
    huge = "文" * SOURCE_BUDGET
    assert spans([], 60, {}) == []
    assert spans([half, half, huge, huge, "x"], 60, {}) == [(0, 2), (2, 3), (3, 4), (4, 5)]
    assert spans([half, half + "a"], 60, {}) == [(0, 1), (1, 2)]


@pytest.mark.parametrize("stream", [False, True])
def test_sparse_dynamic_windows_and_pair_alignment(monkeypatch, stream):
    from types import SimpleNamespace

    texts = ["Alice", "Bob", "长" * 4000, "中" * 2500, "末" * 3600, "Eve"]
    task = task_for(texts)
    selected = []

    def select(_file, entries, *args, **kwargs):
        selected.append([int(e["key"]) for e in entries])
        return [], {}

    processor = ParallelProcessor(max_workers=1, context_selector=SimpleNamespace(select_for_batch=select))
    monkeypatch.setattr("scripts.core.parallel_processor.glossary_manager.get_glossary_for_translation", lambda: None)
    windows = []

    def translate(batch):
        windows.append((batch.start_index, batch.end_index))
        pairs = list(enumerate(batch.texts, 1))[::-1]
        batch.translated_texts = parse_indexed_response(json.dumps({"translations": pairs}), len(pairs))
        return batch

    if stream:
        [(_, values, warnings, failed)] = processor.process_files_stream(iter([task]), translate)
        assert not failed
    else:
        result, warnings = processor.process_files_parallel([task], translate)
        values = result[task.filename]
    assert not warnings
    assert windows == [(0, 3), (3, 4), (4, 6)]
    assert selected == [[1, 4, 7], [10], [13, 16]]
    assert calculate_total_batches([{"texts_to_translate": texts}], 96, task.game_profile) == len(windows)
    assert values == texts
