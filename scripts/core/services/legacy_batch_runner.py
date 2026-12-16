"""Existing batch retry behavior for all games other than Probably Stolen."""
import time
from scripts.app_settings import MAX_RETRIES
from scripts.core.parallel_types import BatchTask
from scripts.core.translation_diagnostics import batch_scope, record
from scripts.utils import i18n
from scripts.core.provider_errors import classify_provider_fatal_error, provider_failure_task_fields, raise_safe_provider_fatal_error

def translate_batch(self, task: BatchTask) -> BatchTask:
    """
    【核心工作流】处理单个批次的翻译任务，包含重试逻辑。
    """
    prompt = self._build_prompt(task)
    batch_num = task.batch_index + 1
    start_time = time.time() # <--- 添加时间记录

    for attempt in range(MAX_RETRIES):
        try:
            # Apply global rate limiting
            from scripts.utils.rate_limiter import rate_limiter
            rate_limiter.wait()

            with batch_scope(attempt=attempt + 1):
                raw_response = self._call_batch_api(self.client, prompt, len(task.texts))
                translated_texts = self._parse_response(
                    raw_response,
                    task.texts,
                    task.file_task.target_lang["code"],
                    task.file_task.game_profile,
                )

            # Check for success: must not be None, must not be the original list, and length must match.
            if translated_texts is not None and translated_texts is not task.texts and len(translated_texts) == len(task.texts):
                task.translated_texts = translated_texts
                elapsed_time = time.time() - start_time # <--- 计算耗时
                record("events", "batch_validation_passed", attempt=attempt + 1, entry_count=len(translated_texts))
                self.logger.info(i18n.t("batch_success", batch_num=batch_num, attempt=attempt + 1, elapsed_time=elapsed_time)) # <--- 传递参数
                return task
            else:
                record("events", "batch_validation_failed", attempt=attempt + 1,
                       expected_count=len(task.texts), actual_count=len(translated_texts or []))
                self.logger.warning(
                    f"Response parsing failed for batch {batch_num} on attempt {attempt + 1}. "
                    f"Expected {len(task.texts)} items, got {len(translated_texts) if translated_texts else 0}."
                )
                raise ValueError("Response parsing failed, triggering retry.")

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
