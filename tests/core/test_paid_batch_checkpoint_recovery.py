"""Regression tests for preserving accepted provider results across workflow failures."""

import sqlite3
import threading
from types import SimpleNamespace

import pytest

from scripts.core.checkpoint_manager import CheckpointManager
from scripts.core.parallel_processor import ParallelProcessor
from scripts.core.parallel_types import BatchResultPersistenceError, FileTask
from scripts.core.services import initial_translation_language_service as language_service
from scripts.core.services.initial_translation_progress_service import LanguageRunState


def _checkpoint(tmp_path):
    return CheckpointManager(
        str(tmp_path / "output"),
        task_id="task",
        run_id="run",
        project_id="project",
        source_snapshot_hash="snapshot",
        config_fingerprint="config",
    )


def _file_task(filename, *texts):
    return FileTask(
        filename=filename,
        file_path=f"localization/{filename}",
        root=".",
        original_lines=[],
        texts_to_translate=list(texts),
        key_map={},
        is_custom_loc=False,
        target_lang={"code": "zh-CN", "name": "Simplified Chinese"},
        source_lang={"code": "en", "name": "English"},
        game_profile={},
        mod_context="",
        provider_name="test",
        output_folder_name="out",
        source_dir=".",
        dest_dir=".",
        client=object(),
        mod_name="Demo",
    )


def _run(checkpoint, tasks, translate, max_workers=1, update_progress=lambda *args, **kwargs: None):
    run_state = LanguageRunState.from_checkpoint(checkpoint, total_files=len(tasks))
    language_service._process_file_tasks(
        processor=ParallelProcessor(max_workers=max_workers, chunk_size_override=1),
        file_task_generator=iter(tasks),
        handler=SimpleNamespace(translate_batch=translate),
        progress_lock=threading.Lock(),
        run_state=run_state,
        update_progress=update_progress,
        rpm_limit=None,
        target_lang=tasks[0].target_lang,
        output_folder_name="out",
        game_profile={},
        proofreading_tracker=object(),
        checkpoint_manager=checkpoint,
        project_id="project",
        version_id=1,
        all_files_content=[],
        total_batches=sum(len(task.texts_to_translate) for task in tasks),
    )
    return run_state


@pytest.mark.parametrize("failure", ["progress", "archive"])
def test_checkpoint_recovers_accepted_batches_even_when_collector_aborts(tmp_path, monkeypatch, failure):
    second_started = threading.Event()
    allow_second_result = threading.Event()
    model_calls = []
    finalized = []

    def translate(batch):
        filename = batch.file_task.filename
        model_calls.append(filename)
        if filename == "a.yml":
            assert second_started.wait(5)
        else:
            second_started.set()
            assert allow_second_result.wait(5)
        batch.translated_texts = [f"translated {batch.texts[0]}"]
        return batch

    def interrupt(filename):
        assert filename == "a.yml"
        assert _checkpoint(tmp_path).get_checkpoint_info()["completed_batches"] == {
            "localization/a.yml": [0],
        }
        allow_second_result.set()
        raise sqlite3.OperationalError("database is locked")

    def archive_file(task, *_args, **_kwargs):
        if failure == "archive":
            interrupt(task.filename)

    def progress(filename="", *, log_message=None, **_kwargs):
        if failure == "progress" and log_message and log_message.startswith("SUCCESS:"):
            interrupt(filename)

    def tasks():
        return [_file_task("a.yml", "first"), _file_task("b.yml", "second")]

    monkeypatch.setattr(language_service, "finalize_translated_file", archive_file)
    with pytest.raises(sqlite3.OperationalError, match="database is locked"):
        _run(_checkpoint(tmp_path), tasks(), translate, max_workers=2, update_progress=progress)

    restored = _checkpoint(tmp_path)
    info = restored.get_checkpoint_info()
    assert info["resume_allowed"]
    assert info["completed_batches"] == {"localization/a.yml": [0], "localization/b.yml": [0]}

    def collect(task, translations, *_args, **_kwargs):
        finalized.append((task.filename, translations, task.checkpoint_positions))

    monkeypatch.setattr(language_service, "finalize_translated_file", collect)
    state = _run(restored, tasks(), translate, max_workers=2)
    assert sorted(model_calls) == ["a.yml", "b.yml"]
    assert sorted(finalized) == [
        ("a.yml", ["translated first"], {0}),
        ("b.yml", ["translated second"], {0}),
    ]
    assert state.successful_batches == 2


@pytest.mark.parametrize("recoverable", [True, False])
def test_checkpoint_write_failure_retries_storage_without_repeating_provider(tmp_path, monkeypatch, recoverable):
    checkpoint = _checkpoint(tmp_path)
    file_task = _file_task("a.yml", "first", "second")
    translate_calls = []
    save_attempts = []

    def translate(batch):
        translate_calls.append(batch.batch_index)
        batch.translated_texts = [f"translated {batch.texts[0]}"]
        return batch

    save = checkpoint.save_checkpoint

    def save_with_failure():
        save_attempts.append(None)
        if not recoverable or len(save_attempts) == 1:
            return False
        return save()

    monkeypatch.setattr(checkpoint, "save_checkpoint", save_with_failure)
    monkeypatch.setattr(language_service, "finalize_translated_file", lambda *args, **kwargs: None)

    if recoverable:
        _run(checkpoint, [file_task], translate)
        assert translate_calls == [0, 1]
        assert len(save_attempts) == 3
        assert _checkpoint(tmp_path).get_checkpoint_info()["completed_batch_count"] == 2
    else:
        with pytest.raises(BatchResultPersistenceError, match="batch 1"):
            _run(checkpoint, [file_task], translate)
        assert translate_calls == [0]
        assert len(save_attempts) == 2
        assert not _checkpoint(tmp_path).get_checkpoint_info()["resume_allowed"]


def test_checkpoint_file_compaction_keeps_results_saved_ahead_of_progress(tmp_path):
    checkpoint = _checkpoint(tmp_path)
    for filename in ("a.yml", "b.yml"):
        assert checkpoint.mark_batch_completed(
            filename,
            batch_index=0,
            start_index=0,
            end_index=1,
            source_texts=["source"],
            source_entry_indices=[0],
            translated_texts=["translated"],
        )

    checkpoint.mark_file_completed(
        "a.yml",
        progress_metadata={"completed_batches": 1, "successful_batches": 1, "failed_batches": 0},
    )

    info = _checkpoint(tmp_path).get_checkpoint_info()
    assert info["completed_files"] == ["a.yml"]
    assert info["completed_batches"] == {"b.yml": [0]}
    assert info["progress"]["successful_batches"] == 2
