"""Associate model batches and written translations with stable source entries."""

from contextlib import contextmanager
from contextvars import ContextVar
from itertools import islice
from pathlib import PurePosixPath

from scripts.core.translation_diagnostics import active, batch_scope, record


_OUTPUT_ORIGINS = ContextVar("translation_diagnostic_output_origins", default=None)


def _relative_file(path):
    normalized = str(path).replace("\\", "/")
    file = PurePosixPath(normalized)
    if file.is_absolute() or ":" in normalized or ".." in file.parts:
        return file.name
    return file.as_posix()


def _entry_key(key_map, index):
    if isinstance(key_map, list):
        info = key_map[index] if index < len(key_map) else {}
    else:
        info = key_map.get(index, {})
    return (info.get("key") or info.get("key_part")) if isinstance(info, dict) else None


@contextmanager
def batch_diagnostics(task):
    file_task = task.file_task
    with batch_scope(
        source_file=_relative_file(file_task.file_path or file_task.filename),
        target_language=file_task.target_lang.get("code"), batch_index=task.batch_index,
        start=task.start_index, end=task.end_index,
    ):
        record("events", "batch_started", entry_count=len(task.texts))
        try:
            yield
        except Exception as error:
            record("events", "batch_error", error_type=type(error).__name__)
            raise
        else:
            record("events", "batch_finished", failed=task.failed, source_fallback=task.fell_back_to_source)
        finally:
            if active("texts"):
                indices = file_task.translation_entry_indices
                if len(indices) != len(file_task.texts_to_translate):
                    indices = range(len(file_task.texts_to_translate))
                record("texts", "batch_result",
                       source_indices=list(indices[task.start_index:task.end_index]),
                       sources=task.texts, parsed_translations=task.translated_texts)


@contextmanager
def file_output(source_file, origin_for_index):
    if not active("texts"):
        yield
        return
    source_name = _relative_file(source_file)
    token = _OUTPUT_ORIGINS.set((source_name, origin_for_index, set()))
    try:
        yield
    except Exception as error:
        record("events", "file_write_error", source_file=source_name, error_type=type(error).__name__)
        raise
    finally:
        _OUTPUT_ORIGINS.reset(token)


def mark_unwritten(start, end):
    output = _OUTPUT_ORIGINS.get()
    if output is not None:
        output[2].update(range(start, end))
        record("events", "legacy_span_missing", source_file=output[0], start=start, end=end)


def record_written_entries(sources, final_values, key_map, target_lang, output_path):
    output = _OUTPUT_ORIGINS.get()
    if output is None:
        return
    source_file, origin_for_index, unwritten = output
    try:
        entries = (
            {"index": index, "localization_key": _entry_key(key_map, index), "source": source,
             "translation": None if index in unwritten else translation,
             "origin": "not_written" if index in unwritten else origin_for_index(index)}
            for index, (source, translation) in enumerate(zip(sources, final_values))
        )
        while page := list(islice(entries, 32)):
            record(
                "texts", "entries_written", source_file=source_file,
                output_file=_relative_file(output_path), target_language=target_lang.get("code"),
                entries=page,
            )
    except Exception:
        record("events", "diagnostic_serialization_failed", stage="file_output")


def initial_origin(task, is_failed):
    def origin_for_index(index):
        if index in task.preserved_origins:
            return task.preserved_origins[index]
        if index in task.reference_translations:
            return "reference"
        if not is_failed and index in task.checkpoint_positions:
            return "checkpoint"
        return "source_fallback" if is_failed else "model"

    return origin_for_index


def incremental_origin(entries):
    def origin_for_index(index):
        entry = entries[index]
        if not entry.get("translation"):
            return "source_fallback"
        return {"model": "model", "reference": "reference", "review": "archive_review"}.get(
            entry.get("resolution"), "archive"
        )

    return origin_for_index
