"""Bounded split retry and durable accepted children for Probably Stolen only."""
import json
import time
from dataclasses import replace

from scripts.core.provider_errors import classify_provider_fatal_error, raise_safe_provider_fatal_error
from scripts.core.translation_output_contract import (
    BATCH_ENVELOPE_SYSTEM_PROMPT, TranslationContractError,
)
from scripts.core.services import probably_stolen_batch_policy as policy
from scripts.core.services import probably_stolen_batch_diagnostics as evidence
from scripts.core.services.probably_stolen_batch_prompt import cache_prompt
from scripts.core.services.probably_stolen_entry_contract import entry_ids, schema
from scripts.core.services import probably_stolen_partial_results as partial
from scripts.core.translation_diagnostics import batch_scope, record as diagnostic_event


def check_cancel(task):
    if task.should_cancel and task.should_cancel():
        from scripts.core.parallel_processor import ProcessingCancelledError
        raise ProcessingCancelledError("Translation cancelled by user.")


def _failure_code(record, error):
    if record.get("finish_reason") == "length":
        return "output_truncated"
    if record.get("refusal"):
        return "provider_refusal"
    if record.get("raw_response_chars") == 0:
        return "empty_response"
    if record.get("actual_count") is not None and record["actual_count"] != record["expected_count"]:
        return "count_mismatch"
    return "invalid_response" if isinstance(error, (ValueError, TranslationContractError)) else "provider_error"


def _request(handler, task, prompt, attempt):
    from scripts.utils.rate_limiter import rate_limiter
    record = {"policy": policy.VERSION, "provider": handler.provider_name, "model": handler.model_id,
              "source_file": task.file_task.file_path or task.file_task.filename,
              "target_language": task.file_task.target_lang["code"],
              "batch_index": task.batch_index, "start": task.start_index, "end": task.end_index,
              "expected_count": len(task.texts), "attempt": attempt, "status": "pending",
              "source_chars": sum(map(len, task.texts)), "prompt_chars": len(prompt),
              "prompt_tokens_estimate": policy.estimate_tokens(prompt),
              "source_tokens_estimate": policy.source_tokens(task.texts),
              "output_budget": None, "omit_output_limit": True, "validate_entries_individually": True, "entry_ids": entry_ids(task)}
    record["full_input_tokens_estimate"] = policy.estimate_tokens(
        prompt + BATCH_ENVELOPE_SYSTEM_PROMPT + json.dumps(schema(entry_ids(task))))
    check_cancel(task)
    rate_limiter.wait()
    check_cancel(task)
    token = evidence.ATTEMPT.set(record)
    started = time.monotonic()
    try:
        with batch_scope(attempt=attempt, start=task.start_index, end=task.end_index):
            raw = handler._call_batch_api(handler.client, prompt, len(task.texts))
        evidence.capture_raw(record, raw)
        if record.get("finish_reason") == "length" or record.get("refusal"):
            raise TranslationContractError("Incomplete provider response")
        values = partial.validate_entries(raw, task, record)
        if any(value is None for value in values):
            record.update(status="failed", code="entry_validation_failed")
            return values, record["code"]
        record["status"] = "success"
        return values, None
    except Exception as error:
        record.update(status="failed", error_type=type(error).__name__, code=(
            "terminology_review" if record.get("terminology_issues") else
            "completeness_review" if record.get("completeness_issues") else _failure_code(record, error)))
        fatal = classify_provider_fatal_error(error, provider=handler.provider_name)
        if fatal is not None:
            record["code"] = "provider_fatal"
            raise_safe_provider_fatal_error(error, provider=handler.provider_name)
        return None, record["code"]
    finally:
        evidence.ATTEMPT.reset(token)
        record["elapsed_seconds"] = round(time.monotonic() - started, 3)
        diagnostic_event("events", "batch_attempt_finished", attempt=attempt, start=task.start_index,
                         end=task.end_index, status=record["status"], code=record.get("code"),
                         error_type=record.get("error_type"), elapsed_seconds=record["elapsed_seconds"])
        path = evidence.save_attempt(task, record)
        if record["status"] == "failed":
            task.warnings.append({"type": "api_error", "message": record["code"],
                                  "diagnostic_path": path, "batch_num": task.batch_index + 1})


def _children(handler, task, depth):
    if len(task.texts) < 2 or depth >= policy.MAX_SPLIT_DEPTH:
        return None
    diagnostic_event("events", "batch_split_retry", start=task.start_index, end=task.end_index, depth=depth + 1)
    middle = len(task.texts) // 2
    left = replace(task, texts=task.texts[:middle], end_index=task.start_index + middle)
    right = replace(task, texts=task.texts[middle:], start_index=task.start_index + middle)
    for child in (left, right):
        child.terminology_constraints = getattr(task, "terminology_constraints", [])
    first = _translate(handler, left, depth + 1)
    second = _translate(handler, right, depth + 1)
    task.warnings.extend(left.warnings + right.warnings)
    return first + second if first is not None and second is not None else None


def _translate(handler, task, depth):
    check_cancel(task)
    prompt = handler._build_prompt(task)
    total = policy.estimate_tokens(prompt + BATCH_ENVELOPE_SYSTEM_PROMPT +
                                   json.dumps(schema(entry_ids(task))))
    oversized = (len(task.texts) > policy.MAX_ENTRIES or policy.source_tokens(task.texts) > policy.SOURCE_TOKENS
                 or total > policy.PROMPT_TOKENS)
    if oversized:
        if len(task.texts) > 1 and depth < policy.MAX_SPLIT_DEPTH:
            return _children(handler, task, depth)
        path = evidence.save_attempt(task, {"status": "blocked", "code": "input_budget_exceeded",
            "policy": policy.VERSION, "prompt_tokens_estimate": total, "source_tokens_estimate": policy.source_tokens(task.texts),
            "start": task.start_index, "end": task.end_index, "paid_call": False})
        task.warnings.append({"type": "input_budget_exceeded", "diagnostic_path": path})
        return None
    key = evidence.cache_key(handler, cache_prompt(task, prompt))
    cached = evidence.cached_result(task, key)
    if cached is not None:
        diagnostic_event("events", "batch_cached_result_reused", start=task.start_index, end=task.end_index)
        return cached
    retained = partial.load(task, key)
    if retained is not None and any(value is not None for value in retained):
        return partial.retry_missing(handler, task, key, retained, depth, _translate)
    if evidence.split_record(task, key):
        return _children(handler, task, depth)
    values, error = _request(handler, task, prompt, 1)
    if error == "provider_error":
        diagnostic_event("events", "batch_retry_scheduled", attempt=2, delay_seconds=2)
        # Transient transport failures get one bounded retry, not an expanding request tree.
        for _ in range(20):
            check_cancel(task)
            time.sleep(0.1)
        values, error = _request(handler, task, prompt, 2)
    if values is not None and any(value is None for value in values):
        partial.save(task, key, values)
        if depth >= policy.MAX_SPLIT_DEPTH:
            return None
        # All-invalid responses use a bounded split; partially valid responses retry only gaps.
        if all(value is None for value in values):
            if len(values) > 1:
                evidence.split_record(task, key, save=True)
                return _children(handler, task, depth)
            values, error = _request(handler, task, prompt, 2)
            if values is None or any(value is None for value in values):
                return None
        else:
            return partial.retry_missing(handler, task, key, values, depth, _translate)
    if values is not None:
        evidence.save_result(task, key, values)
        return values
    if error in {"provider_error", "provider_refusal", "completeness_review", "terminology_review"}:
        return None
    if len(task.texts) > 1 and depth < policy.MAX_SPLIT_DEPTH:
        evidence.split_record(task, key, save=True)
    return _children(handler, task, depth)


def translate_batch(handler, task):
    task.translated_texts = _translate(handler, task, 0)
    task.failed = task.translated_texts is None
    if task.failed:
        task.warnings.append({"type": "batch_failed", "message": "Split retry exhausted; accepted children retained."})
    return task
