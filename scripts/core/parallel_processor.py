# scripts/core/parallel_processor.py
"""
多文件并行处理器
实现真正的批次级全局并行调度，确保所有批次能同时运行
职责：批次级并行调度，不包含文件操作逻辑
"""

import os
import logging
import concurrent.futures
import threading
from contextvars import copy_context
from typing import List, Dict, Any, Callable, Optional, Tuple
from scripts.core.local_providers import LOCAL_OPENAI_PROVIDERS
from scripts.core.parallel_types import FileTask, BatchTask
from scripts.core.services.probably_stolen_batch_policy import file_spans
from scripts.core.provider_errors import ProviderFatalError
from scripts.core.translation_diagnostic_texts import batch_diagnostics
from scripts.core.glossary_manager import glossary_manager
from scripts.utils import i18n
from scripts.app_settings import CHUNK_SIZE, LOCAL_LLM_CHUNK_SIZE, OLLAMA_CHUNK_SIZE


class ProcessingCancelledError(RuntimeError):
    """Raised after cooperative cancellation has stopped batch scheduling."""


class ParallelProcessor:
    LOCAL_PROVIDERS = LOCAL_OPENAI_PROVIDERS | {"ollama"}

    """批次级全局并行处理器 - 实现真正的批次级并行调度"""

    def __init__(
        self,
        max_workers: int = 24,
        chunk_size_override: Optional[int] = None,
        source_context_overlap: int = 0,
        context_selector: Optional[Any] = None,
    ):
        self.max_workers = max_workers
        self.chunk_size_override = max(1, int(chunk_size_override)) if chunk_size_override else None
        self.source_context_overlap = max(0, int(source_context_overlap or 0))
        self.context_selector = context_selector
        self.logger = logging.getLogger(__name__)

    def process_files_parallel(
        self,
        file_tasks: List[FileTask],
        translation_function: Callable,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        *,
        skip_source_fallback: bool = False,
    ) -> Tuple[Dict[str, List[str]], List[Dict[str, Any]]]:
        if not file_tasks:
            return {}, []
        
        batch_tasks = self._create_batch_tasks(file_tasks)
        self.logger.info(i18n.t("parallel_processing_start", count=len(batch_tasks)))
        
        batch_results, all_warnings = self._process_batches_parallel(batch_tasks, translation_function, progress_callback)
        
        options = {"skip_source_fallback": True} if skip_source_fallback else {}
        file_results = self._collect_file_results(file_tasks, batch_results, **options)
        
        self.logger.info(i18n.t("all_files_processing_completed", count=len(file_results)))
        return file_results, all_warnings

    def _create_batch_tasks(self, file_tasks: List[FileTask]) -> List[BatchTask]:
        batch_tasks = []
        global_batch_index = 0
        
        for file_task in file_tasks:
            if not file_task.texts_to_translate:
                continue

            ranges = file_spans(file_task, self.chunk_size_override, self._resolve_chunk_size(file_task.provider_name))
            texts = file_task.texts_to_translate
            translation_indices = self._translation_entry_indices(file_task, len(texts))
            for i, end in ranges:
                batch_texts = texts[i:end]
                batch_task = self._make_batch_task(
                    file_task, global_batch_index, i, batch_texts, translation_indices[i:]
                )
                batch_tasks.append(batch_task)
                global_batch_index += 1
        
        return batch_tasks

    def _make_batch_task(
        self,
        file_task: FileTask,
        batch_index: int,
        start_index: int,
        texts: List[str],
        translation_indices: List[int],
    ) -> BatchTask:
        batch_task = BatchTask(
            file_task=file_task,
            batch_index=batch_index,
            start_index=start_index,
            end_index=start_index + len(texts),
            texts=texts,
            context_entries=self._build_source_context(
                file_task, translation_indices[:len(texts)]
            ),
        )
        if self.context_selector is not None:
            source_entries = self._source_entries(file_task)
            requested_entries = [
                source_entries[index]
                for index in translation_indices[:len(texts)]
                if 0 <= index < len(source_entries)
            ]
            summaries, metadata = self.context_selector.select_for_batch(
                file_task.file_path or file_task.filename,
                requested_entries,
            )
            batch_task.context_summaries = summaries
            batch_task.context_metadata = metadata
        return batch_task

    @staticmethod
    def _translation_entry_indices(file_task: FileTask, text_count: int) -> List[int]:
        indices = list(file_task.translation_entry_indices)
        if len(indices) != text_count:
            return list(range(text_count))
        return indices

    @staticmethod
    def _source_entries(file_task: FileTask) -> List[Dict[str, str]]:
        if file_task.source_entries:
            return [
                {
                    "key": str(entry.get("key", entry.get("key_part", ""))),
                    "source": str(entry.get("source", "")),
                }
                for entry in file_task.source_entries
            ]

        key_map = file_task.key_map
        entries = []
        for index, source in enumerate(file_task.texts_to_translate):
            key_info = key_map.get(index, {}) if isinstance(key_map, dict) else {}
            if isinstance(key_map, list) and index < len(key_map):
                key_info = key_map[index]
            entries.append({
                "key": str(key_info.get("key", key_info.get("key_part", ""))),
                "source": source,
            })
        return entries

    def _build_source_context(
        self,
        file_task: FileTask,
        translation_indices: List[int],
    ) -> List[Dict[str, str]]:
        if self.source_context_overlap <= 0 or not translation_indices:
            return []

        source_entries = self._source_entries(file_task)
        requested_indices = set(translation_indices)
        context_indices = set()
        for source_index in translation_indices:
            for distance in range(1, self.source_context_overlap + 1):
                for candidate in (source_index - distance, source_index + distance):
                    if 0 <= candidate < len(source_entries) and candidate not in requested_indices:
                        context_indices.add(candidate)

        return [
            source_entries[index]
            for index in range(len(source_entries))
            if index in context_indices
        ]

    def _process_batches_parallel(
        self,
        batch_tasks: List[BatchTask],
        translation_function: Callable,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> Tuple[Dict[Tuple[str, int], BatchTask], List[Dict[str, Any]]]:
        if not batch_tasks:
            return {}, []

        batch_results = {}
        all_warnings = []

        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            abort_event = threading.Event()
            future_to_batch = {
                executor.submit(
                    copy_context().run,
                    self._process_single_batch_guarded,
                    batch,
                    translation_function,
                    abort_event,
                ): batch
                for batch in batch_tasks
            }

            total_batches = len(batch_tasks)
            completed_batches = 0
            cancellation_error = None
            
            for future in concurrent.futures.as_completed(future_to_batch):
                batch_task = future_to_batch[future]
                try:
                    processed_task, warnings = future.result()
                except ProcessingCancelledError as exc:
                    # A fatal batch sets abort_event; already-queued batches then
                    # report cancellation too. Keep inspecting futures so the
                    # originating ProviderFatalError cannot be masked by ordering.
                    abort_event.set()
                    if cancellation_error is None:
                        cancellation_error = exc
                    continue
                except ProviderFatalError:
                    abort_event.set()
                    self._cancel_pending(future_to_batch)
                    raise
                batch_key = (batch_task.file_task.filename, batch_task.batch_index)
                batch_results[batch_key] = processed_task
                if warnings:
                    all_warnings.extend(warnings)
                
                completed_batches += 1
                if progress_callback:
                    try:
                        progress_callback(completed_batches, total_batches)
                    except Exception as e:
                        self.logger.error(f"Error in progress callback: {e}")

            if cancellation_error is not None:
                raise cancellation_error

        if any(task.failed for task in batch_results.values()):
            failed_count = sum(1 for task in batch_results.values() if task.failed)
            self.logger.error(f"{failed_count}/{len(batch_tasks)} translation batches failed.")
            api_error = next(
                (
                    warning.get("message")
                    for warning in reversed(all_warnings)
                    if warning.get("type") == "api_error" and warning.get("message")
                ),
                None,
            )
            if api_error:
                raise RuntimeError(api_error)
            raise RuntimeError("One or more translation batches failed. Halting workflow.")

        fallback_count = sum(1 for task in batch_results.values() if task.fell_back_to_source)
        if fallback_count:
            self.logger.warning(
                f"{fallback_count}/{len(batch_tasks)} translation batches fell back to source text."
            )

        return batch_results, all_warnings

    def _resolve_chunk_size(self, provider_name: str) -> int:
        if self.chunk_size_override:
            return self.chunk_size_override
        if provider_name == "ollama":
            return OLLAMA_CHUNK_SIZE
        if provider_name in self.LOCAL_PROVIDERS:
            return LOCAL_LLM_CHUNK_SIZE
        return CHUNK_SIZE

    def _notify_batch_progress(
        self,
        callback: Optional[Callable[[BatchTask], None]],
        processed_task: BatchTask,
    ) -> None:
        if not callback:
            return
        try:
            callback(processed_task)
        except Exception as e:
            self.logger.error(f"Error in batch progress callback: {e}")

    def _resolve_batch_future(
        self,
        future: concurrent.futures.Future,
        batch_task: BatchTask,
        filename: str,
        batch_index: int,
    ) -> Tuple[BatchTask, List[Dict[str, Any]]]:
        try:
            return future.result()
        except ProcessingCancelledError:
            raise
        except concurrent.futures.CancelledError as exc:
            raise ProcessingCancelledError("Translation cancelled by user.") from exc
        except ProviderFatalError:
            raise
        except Exception as e:
            self.logger.error(
                f"Critical error in batch processing thread for {filename} "
                f"batch {batch_index}: {e}"
            )
            batch_task.failed = True
            batch_task.translated_texts = batch_task.texts
            return batch_task, []

    def _process_single_batch(
        self,
        batch_task: BatchTask,
        translation_function: Callable
    ) -> Tuple[BatchTask, List[Dict[str, Any]]]:
        warnings = []
        
        # Initial Translation Pass
        processed_task = translation_function(batch_task)
        if processed_task.warnings:
            warnings.extend(processed_task.warnings)
        
        if processed_task.translated_texts is None:
            processed_task.failed = True
            return processed_task, warnings

        # Glossary Validation (Warnings only)
        glossary = glossary_manager.get_glossary_for_translation()
        if glossary:
            simple_glossary = {}
            source_lang_code = processed_task.file_task.source_lang.get("code")
            target_lang_code = processed_task.file_task.target_lang.get("code")
            if source_lang_code and target_lang_code and 'entries' in glossary:
                for entry in glossary.get('entries', []):
                    translations = entry.get('translations', {})
                    source_term = translations.get(source_lang_code)
                    target_term = translations.get(target_lang_code)
                    if source_term and target_term and isinstance(source_term, str) and isinstance(target_term, str):
                        simple_glossary[source_term] = target_term
            if simple_glossary:
                from scripts.utils.glossary_validator import GlossaryValidator
                validator = GlossaryValidator()
                validation_warnings = validator.validate_batch(processed_task, simple_glossary)
                if validation_warnings:
                    warnings.extend(validation_warnings)

        return processed_task, warnings

    def _process_single_batch_guarded(
        self,
        batch_task: BatchTask,
        translation_function: Callable,
        abort_event: threading.Event,
        should_cancel: Optional[Callable[[], bool]] = None,
    ) -> Tuple[BatchTask, List[Dict[str, Any]]]:
        if abort_event.is_set() or (should_cancel and should_cancel()):
            abort_event.set()
            raise ProcessingCancelledError("Translation cancelled by user.")
        batch_task.should_cancel = lambda: abort_event.is_set() or bool(should_cancel and should_cancel())
        try:
            with batch_diagnostics(batch_task):
                return self._process_single_batch(batch_task, translation_function)
        except ProviderFatalError:
            abort_event.set()
            raise

    @staticmethod
    def _cancel_pending(futures: Any) -> None:
        for future in futures:
            future.cancel()

    def _submit_guarded_batch(
        self,
        executor: concurrent.futures.ThreadPoolExecutor,
        batch_task: BatchTask,
        translation_function: Callable,
        abort_event: threading.Event,
        should_cancel: Optional[Callable[[], bool]] = None,
    ) -> concurrent.futures.Future:
        return executor.submit(
            copy_context().run,
            self._process_single_batch_guarded,
            batch_task,
            translation_function,
            abort_event,
            should_cancel,
        )

    def _resolve_stream_batch_future(
        self,
        future: concurrent.futures.Future,
        batch_task: BatchTask,
        filename: str,
        batch_index: int,
        abort_event: threading.Event,
        pending_futures: Any,
    ) -> Tuple[BatchTask, List[Dict[str, Any]]]:
        try:
            return self._resolve_batch_future(future, batch_task, filename, batch_index)
        except (ProviderFatalError, ProcessingCancelledError):
            abort_event.set()
            self._cancel_pending(pending_futures)
            raise

    def _resolve_stream_done_futures(
        self,
        done: Any,
        future_to_info: dict,
        abort_event: threading.Event,
        should_cancel: Optional[Callable[[], bool]],
    ) -> Tuple[list, Optional[ProcessingCancelledError]]:
        resolved = []
        cancellation_error = None
        for future in done:
            if should_cancel and should_cancel():
                abort_event.set()
                self._cancel_pending(future_to_info)
                raise ProcessingCancelledError("Translation cancelled by user.")
            file_identity, batch_index, batch_task = future_to_info.pop(future)
            try:
                processed_task, warnings = self._resolve_stream_batch_future(
                    future,
                    batch_task,
                    batch_task.file_task.filename,
                    batch_index,
                    abort_event,
                    future_to_info,
                )
            except ProcessingCancelledError as exc:
                if cancellation_error is None:
                    cancellation_error = exc
                continue
            resolved.append((file_identity, batch_index, processed_task, warnings))
        return resolved, cancellation_error

    def _record_stream_batch(
        self,
        file_identity: str,
        batch_index: int,
        processed_task: BatchTask,
        warnings: List[Dict[str, Any]],
        progress_callback: Optional[Callable[[BatchTask], None]],
        file_buffers: Dict[str, Dict[int, BatchTask]],
        file_batch_counts: Dict[str, int],
        file_warning_buffers: Dict[str, List[Dict[str, Any]]],
    ) -> Optional[Tuple[FileTask, List[str], List[Dict[str, Any]], bool]]:
        self._notify_batch_progress(progress_callback, processed_task)
        if file_identity not in file_buffers:
            return None
        file_buffers[file_identity][batch_index] = processed_task
        if warnings:
            file_warning_buffers.setdefault(file_identity, []).extend(warnings)
        if len(file_buffers[file_identity]) != file_batch_counts[file_identity]:
            return None

        sorted_batches = [
            file_buffers[file_identity][index]
            for index in range(file_batch_counts[file_identity])
        ]
        file_task = sorted_batches[0].file_task
        translated_texts = []
        failed = False
        for batch in sorted_batches:
            failed = failed or batch.failed or batch.fell_back_to_source
            translated_texts.extend(batch.translated_texts or [])
        file_warnings = file_warning_buffers.get(file_identity, [])
        if failed:
            self.logger.error(f"File {file_task.filename} incomplete or failed.")
        del file_buffers[file_identity]
        del file_batch_counts[file_identity]
        file_warning_buffers.pop(file_identity, None)
        return file_task, translated_texts, file_warnings, failed

    def process_files_stream(
        self,
        file_tasks_generator: Any,
        translation_function: Callable,
        batch_progress_callback: Optional[Callable[[BatchTask], None]] = None,
        should_cancel: Optional[Callable[[], bool]] = None,
    ) -> Any:
        """Yield files while ensuring consumer errors stop queued provider work."""
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            abort_event = threading.Event()
            future_to_info = {}
            try:
                yield from self._stream_file_results(
                    executor, abort_event, future_to_info, file_tasks_generator,
                    translation_function, batch_progress_callback, should_cancel,
                )
            except BaseException:
                abort_event.set()
                self._cancel_pending(future_to_info)
                raise

    def _stream_file_results(
        self,
        executor: concurrent.futures.ThreadPoolExecutor,
        abort_event: threading.Event,
        future_to_info: dict,
        file_tasks_generator: Any,
        translation_function: Callable,
        batch_progress_callback: Optional[Callable[[BatchTask], None]],
        should_cancel: Optional[Callable[[], bool]],
    ) -> Any:
        # Buffer to hold incomplete file batches: {stable file identity: {batch_index: BatchTask}}
        file_buffers: Dict[str, Dict[int, BatchTask]] = {}
        # Track total batches expected per file: {filename: total_batches}
        file_batch_counts: Dict[str, int] = {}
        file_warning_buffers: Dict[str, List[Dict[str, Any]]] = {}
        # Helper to submit batches for a file
        def submit_file(file_task: FileTask):
            if should_cancel and should_cancel():
                abort_event.set()
                raise ProcessingCancelledError("Translation cancelled by user.")
            if not file_task.texts_to_translate:
                # Handle empty file immediately
                return True, (file_task, [], [], False)
                
            ranges = file_spans(file_task, self.chunk_size_override, self._resolve_chunk_size(file_task.provider_name))
            texts = file_task.texts_to_translate
            file_identity = file_task.file_path or file_task.filename
            translation_indices = self._translation_entry_indices(file_task, len(texts))
            total_batches = len(ranges)
            file_batch_counts[file_identity] = total_batches
            file_buffers[file_identity] = {}
            file_warning_buffers[file_identity] = []
                
            for batch_index, (i, end) in enumerate(ranges):
                batch_texts = texts[i:end]
                    
                batch_task = self._make_batch_task(
                    file_task,
                    batch_index,
                    i,
                    batch_texts,
                    translation_indices[i:],
                )
                future = self._submit_guarded_batch(
                    executor, batch_task, translation_function, abort_event, should_cancel
                )
                future_to_info[future] = (file_identity, batch_index, batch_task)
            return False, None

        # Bound pending batches because each future retains its FileTask.
        MAX_PENDING_BATCHES = self.max_workers * 4
        pending_batches_count = 0
            
        iterator = iter(file_tasks_generator)
        done_consuming = False
        stream_cancellation_error = None
            
        while not done_consuming or future_to_info:
            if should_cancel and should_cancel():
                abort_event.set()
                self._cancel_pending(future_to_info)
                raise ProcessingCancelledError("Translation cancelled by user.")
            # 1. Submit new tasks if we have capacity
            while not done_consuming and pending_batches_count < MAX_PENDING_BATCHES:
                try:
                    file_task = next(iterator)
                    is_empty, empty_result = submit_file(file_task)
                    if is_empty:
                        yield empty_result
                    else:
                        # Update pending count
                        pending_batches_count += file_batch_counts[file_task.file_path or file_task.filename]
                except StopIteration:
                    done_consuming = True
                
            # 2. Wait for at least one future to complete
            if future_to_info:
                # wait for first completed
                done, _ = concurrent.futures.wait(
                    future_to_info.keys(),
                    timeout=0.25,
                    return_when=concurrent.futures.FIRST_COMPLETED
                )
                resolved, cancellation_error = self._resolve_stream_done_futures(
                    done, future_to_info, abort_event, should_cancel
                )
                if cancellation_error and stream_cancellation_error is None:
                    stream_cancellation_error = cancellation_error
                    # Stop consuming/submitting new files, but drain every
                    # already-submitted future to preserve a later fatal error.
                    done_consuming = True
                for file_identity, batch_index, processed_task, warnings in resolved:
                    pending_batches_count -= 1
                    result = self._record_stream_batch(
                        file_identity,
                        batch_index,
                        processed_task,
                        warnings,
                        batch_progress_callback,
                        file_buffers,
                        file_batch_counts,
                        file_warning_buffers,
                    )
                    if result is not None:
                        yield result

        if stream_cancellation_error is not None:
            raise stream_cancellation_error

    def _collect_file_results(
        self,
        file_tasks: List[FileTask],
        batch_results: Dict[Tuple[str, int], BatchTask],
        *,
        skip_source_fallback: bool = False,
    ) -> Dict[str, List[str]]:
        file_results = {}
        
        grouped_batch_results: Dict[str, Dict[int, BatchTask]] = {}
        for (filename, batch_idx), task in batch_results.items():
            if filename not in grouped_batch_results:
                grouped_batch_results[filename] = {}
            grouped_batch_results[filename][batch_idx] = task
        
        for file_task in file_tasks:
            if not file_task.texts_to_translate:
                file_results[file_task.filename] = []
                continue

            file_translated_texts = []
            file_failed = False
            
            file_batches = grouped_batch_results.get(file_task.filename, {})
            # Check if we have all batches
            # In the original code, we didn't strictly check if we have ALL batches, 
            # but we iterated sorted keys. 
            # If a batch was missing (e.g. exception), it would be skipped, length mismatch -> fallback.
            
            sorted_batch_indices = sorted(file_batches.keys())

            for batch_idx in sorted_batch_indices:
                task = file_batches[batch_idx]
                if task.failed or task.fell_back_to_source:
                    file_failed = True
                    break
                file_translated_texts.extend(task.translated_texts)

            if file_failed or len(file_translated_texts) != len(file_task.texts_to_translate):
                if skip_source_fallback:
                    continue
                from scripts.core.game_adapters.registry import resource_adapter
                if resource_adapter(file_task.game_profile):
                    raise RuntimeError(f"Incomplete game resource translation: {file_task.filename}")
                self.logger.error(f"File translation failed for {file_task.filename}, using fallback.")
                file_results[file_task.filename] = file_task.texts_to_translate
            else:
                file_results[file_task.filename] = file_translated_texts
                self.logger.info(i18n.t("file_translation_completed", filename=file_task.filename))

        return file_results
