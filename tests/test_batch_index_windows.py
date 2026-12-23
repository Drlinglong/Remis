from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts.core.parallel_processor import ParallelProcessor
from scripts.core.parallel_types import BatchTask, FileTask
from scripts.core.services.initial_translation_language_service import _batch_entry_indices


def _file_task(indices):
    return FileTask(
        filename="demo.yml",
        root=".",
        original_lines=[],
        texts_to_translate=["One", "Two", "Three", "Four", "Five"],
        key_map={},
        is_custom_loc=False,
        target_lang={},
        source_lang={},
        game_profile={},
        mod_context="",
        provider_name="test",
        output_folder_name="out",
        source_dir=".",
        dest_dir=".",
        client=None,
        mod_name="Demo",
        source_entries=[{"key": str(index), "source": str(index)} for index in range(15)],
        translation_entry_indices=indices,
    )


@pytest.mark.parametrize("stream", [False, True])
def test_processor_passes_only_each_batch_index_window(monkeypatch, stream):
    file_task = _file_task([3, 5, 8, 10, 13])
    select = Mock(return_value=([], {}))
    processor = ParallelProcessor(
        max_workers=1,
        chunk_size_override=2,
        source_context_overlap=1,
        context_selector=SimpleNamespace(select_for_batch=select),
    )
    monkeypatch.setattr(
        "scripts.core.parallel_processor.glossary_manager.get_glossary_for_translation",
        lambda: None,
    )
    make_batch = Mock(wraps=processor._make_batch_task)
    monkeypatch.setattr(processor, "_make_batch_task", make_batch)

    def translate(batch):
        batch.translated_texts = [text.upper() for text in batch.texts]
        return batch

    if stream:
        [(result_task, translated, warnings, failed)] = list(
            processor.process_files_stream(iter([file_task]), translate)
        )
        assert result_task is file_task
        assert not failed
    else:
        results, warnings = processor.process_files_parallel([file_task], translate)
        translated = results[file_task.filename]

    assert not warnings
    assert translated == ["ONE", "TWO", "THREE", "FOUR", "FIVE"]
    assert [call.args[-1] for call in make_batch.call_args_list] == [[3, 5], [8, 10], [13]]
    assert [[entry["key"] for entry in call.args[1]] for call in select.call_args_list] == [
        ["3", "5"], ["8", "10"], ["13"],
    ]


class _SliceOnlyIndices(list):
    def __iter__(self):
        raise AssertionError("Checkpoint lookup iterated the full file index list")


@pytest.mark.parametrize(
    ("indices", "expected"),
    [
        (_SliceOnlyIndices([3, 5, 8, 10, 13]), [8, 10]),
        (_SliceOnlyIndices([3, 5, 8]), [2, 3]),
        (_SliceOnlyIndices(), [2, 3]),
    ],
)
def test_checkpoint_index_lookup_slices_sparse_or_fallback_positions(indices, expected):
    file_task = _file_task(indices)
    batch = BatchTask(file_task, 1, 2, 4, file_task.texts_to_translate[2:4])

    assert _batch_entry_indices(batch) == expected
