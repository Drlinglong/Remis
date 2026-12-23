"""Bounded retries for ordinary initial and incremental translation batches."""
import time
from dataclasses import dataclass, replace

from scripts.app_settings import MAX_RETRIES
from scripts.core.parallel_types import BatchTask
from scripts.core.translation_diagnostics import batch_scope, record
from scripts.core.translation_repetition import repeated_translation
from scripts.core.translation_output_contract import (
    TranslationContractError, indexed_translation, parse_indexed_response,
)
from scripts.utils.text_clean import normalize_model_output
from scripts.utils import i18n
from scripts.core.provider_errors import (
    classify_provider_fatal_error, is_context_length_error, provider_failure_task_fields,
    raise_safe_provider_fatal_error,
)

MAX_SPLIT_DEPTH = 2
MIN_SPLIT_ENTRIES = 8


def _check_cancel(task):
    should_cancel = getattr(task, "should_cancel", None)
    if should_cancel and should_cancel():
        from scripts.core.parallel_processor import ProcessingCancelledError
        raise ProcessingCancelledError("Translation cancelled by user.")


@dataclass
class _RetryState:
    """Monotonic split depth, private to one original batch."""
    depth: int = 0


def _split(handler, task, depth, state):
    """Keep children private to this worker. Only the root owns progress and checkpoints."""
    state.depth = max(state.depth, depth + 1)
    middle = len(task.texts) // 2
    record("events", "batch_split_retry", depth=depth + 1, start=task.start_index,
           middle=task.start_index + middle, end=task.end_index)
    merged = []
    for start, end in ((0, middle), (middle, len(task.texts))):
        child = replace(task, texts=task.texts[start:end], start_index=task.start_index + start,
                        end_index=task.start_index + end)
        with batch_scope(start=child.start_index, end=child.end_index, split_depth=depth + 1):
            # A failed left half already showed this size is unreliable.
            if depth + 1 < state.depth:
                _check_cancel(child)
                values = _split(handler, child, depth + 1, state)
            else:
                values = _translate(handler, child, depth + 1, state)
        task.warnings.extend(child.warnings)
        if values is None:
            return None
        merged.extend(values)
    return merged


@indexed_translation()
def translate_batch(self, task: BatchTask) -> BatchTask:
    values = _translate(self, task, 0, _RetryState())
    if values is not None:
        task.translated_texts = values
        return task

    batch_num = task.batch_index + 1
    self.logger.error("Batch %s exhausted retries. Falling back to original texts.", batch_num)
    task.failed = True
    task.fell_back_to_source = True
    task.translated_texts = task.texts
    task.warnings.append({
        "type": "fallback_to_source",
        "batch_num": batch_num,
        "provider": self.provider_name,
        "message": "Batch failed after retries and fell back to source text.",
    })
    return task


def _translate(self, task, depth, state):
    from scripts.utils.rate_limiter import rate_limiter

    _check_cancel(task)
    prompt = self._build_prompt(task)
    batch_num = task.batch_index + 1
    start_time = time.time()
    profile = task.file_task.game_profile or {}
    preserve = profile.get("format_adapter_id") == "surviving_mars_csv"

    for attempt in range(MAX_RETRIES):
        _check_cancel(task)
        rate_limiter.wait()
        _check_cancel(task)
        try:
            with batch_scope(attempt=attempt + 1):
                raw_response = self._call_batch_api(self.client, prompt, len(task.texts))
                ordered = parse_indexed_response(raw_response, len(task.texts))
                for index, (source, text) in enumerate(zip(task.texts, ordered), 1):
                    if repeated_translation(source, text, profile.get("id", "")):
                        record("events", "batch_validation_failed", phase="translation_content",
                               code="repeated_output", entry_id=index)
                        raise TranslationContractError("Repeated translation output")
                if any(not text.strip() and source.strip() for source, text in zip(task.texts, ordered)):
                    record("events", "batch_validation_failed", phase="output_envelope", code="empty_translation")
                    raise TranslationContractError("Empty translation for non-empty source")
                translated_texts = [
                    normalize_model_output(text, task.file_task.target_lang["code"], preserve_newlines=preserve)
                    for text in ordered
                ]

            record("events", "batch_validation_passed", attempt=attempt + 1, entry_count=len(translated_texts))
            self.logger.info(i18n.t("batch_success", batch_num=batch_num, attempt=attempt + 1,
                                    elapsed_time=time.time() - start_time))
            return translated_texts

        except Exception as e:
            error_text = f"Provider request failed ({type(e).__name__})."
            fatal_error = classify_provider_fatal_error(
                e,
                provider=self.provider_name,
            )
            if fatal_error is not None:
                error_text = provider_failure_task_fields(fatal_error)["attention_reason"]
                self.logger.error("API call failed for batch %s: %s", batch_num, error_text)
                task.warnings.append({
                    "type": "provider_fatal",
                    "batch_num": batch_num,
                    "attempt": attempt + 1,
                    "provider": self.provider_name,
                    "message": error_text,
                })
                record("events", "batch_attempt_failed", attempt=attempt + 1, code="provider_fatal", error_type=type(e).__name__)
                raise_safe_provider_fatal_error(e, provider=self.provider_name)
            self.logger.error("API call failed for batch %s: %s", batch_num, error_text)
            warning_code = "api_error"
            if is_context_length_error(e):
                warning_code = "context_exceeded"
            record("events", "batch_attempt_failed", attempt=attempt + 1, code=warning_code, error_type=type(e).__name__)
            task.warnings.append({
                "type": warning_code,
                "batch_num": batch_num,
                "attempt": attempt + 1,
                "provider": self.provider_name,
                "message": error_text,
            })

            if attempt < MAX_RETRIES - 1:
                _check_cancel(task)
                if (depth < MAX_SPLIT_DEPTH and len(task.texts) >= MIN_SPLIT_ENTRIES
                        and (isinstance(e, TranslationContractError) or warning_code == "context_exceeded")):
                    return _split(self, task, depth, state)
                # 429 速率限制：使用指数退避（等待时间远长于普通错误）
                error_str = str(e).lower()
                if "429" in error_str or "rate limit" in error_str or "too many requests" in error_str:
                    delay = 30 * (2 ** attempt)  # 30s, 60s, 120s ...
                    self.logger.warning(
                        f"Rate limit (429) hit for batch {batch_num}. "
                        f"Waiting {delay}s before retry {attempt + 1}/{MAX_RETRIES}..."
                    )
                else:
                    delay = (attempt + 1) * 2  # 普通错误：2s, 4s, ...
                    self.logger.warning(i18n.t("retrying_batch", batch_num=batch_num, attempt=attempt + 1, max_retries=MAX_RETRIES, delay=delay))
                record("events", "batch_retry_scheduled", attempt=attempt + 2, delay_seconds=delay)
                time.sleep(delay)

    return None
