"""Existing batch retry behavior for all games other than Probably Stolen."""
import time
from scripts.app_settings import MAX_RETRIES
from scripts.core.parallel_types import BatchTask
from scripts.core.translation_diagnostics import batch_scope, record
from scripts.core.translation_output_contract import (
    TranslationContractError, indexed_translation, parse_indexed_response,
)
from scripts.utils.text_clean import normalize_model_output
from scripts.utils import i18n
from scripts.core.provider_errors import classify_provider_fatal_error, provider_failure_task_fields, raise_safe_provider_fatal_error


@indexed_translation()
def translate_batch(self, task: BatchTask) -> BatchTask:
    """
    【核心工作流】处理单个批次的翻译任务，包含重试逻辑。
    """
    prompt = self._build_prompt(task)
    batch_num = task.batch_index + 1
    start_time = time.time()
    preserve = (task.file_task.game_profile or {}).get("format_adapter_id") == "surviving_mars_csv"

    for attempt in range(MAX_RETRIES):
        try:
            # Apply global rate limiting
            from scripts.utils.rate_limiter import rate_limiter
            rate_limiter.wait()

            with batch_scope(attempt=attempt + 1):
                raw_response = self._call_batch_api(self.client, prompt, len(task.texts))
                ordered = parse_indexed_response(raw_response, len(task.texts))
                if any(not text.strip() and source.strip() for source, text in zip(task.texts, ordered)):
                    record("events", "batch_validation_failed", phase="output_envelope", code="empty_translation")
                    raise TranslationContractError("Empty translation for non-empty source")
                translated_texts = [
                    normalize_model_output(text, task.file_task.target_lang["code"], preserve_newlines=preserve)
                    for text in ordered
                ]

            task.translated_texts = translated_texts
            record("events", "batch_validation_passed", attempt=attempt + 1, entry_count=len(translated_texts))
            self.logger.info(i18n.t("batch_success", batch_num=batch_num, attempt=attempt + 1,
                                    elapsed_time=time.time() - start_time))
            return task

        except Exception as e:
            upstream_error_text = str(e)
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
            if "context size has been exceeded" in upstream_error_text.lower() or "context length" in upstream_error_text.lower():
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

    self.logger.error(f"Batch {batch_num} failed after {MAX_RETRIES} attempts. Falling back to original texts.")
    task.failed = True
    task.fell_back_to_source = True
    task.translated_texts = task.texts
    task.warnings.append({
        "type": "fallback_to_source",
        "batch_num": batch_num,
        "provider": self.provider_name,
        "message": "Batch failed after retries and fell back to source text.",
    })
    # We still return the task object so the aggregator can see it failed but has text
    return task
