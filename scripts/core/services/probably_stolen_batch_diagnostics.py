"""Bounded per-request evidence. Never capture headers, credentials or exception text."""
import hashlib
import json
import uuid
from contextvars import ContextVar
from pathlib import Path

ATTEMPT = ContextVar("probably_stolen_attempt", default=None)
RAW_LIMIT = 16384


def completion_budget(default):
    attempt = ATTEMPT.get()
    return attempt["output_budget"] if attempt is not None and attempt.get("output_budget") else default


def apply_request_budget(request):
    attempt = ATTEMPT.get()
    if attempt is not None and attempt.get("omit_output_limit"):
        for container in (request, request.get("extra_body") or {}):
            for key in ("max_completion_tokens", "max_tokens", "max_output_tokens"):
                container.pop(key, None)
        return request
    if attempt is not None and attempt.get("output_budget"):
        request["max_completion_tokens"] = attempt["output_budget"]
        if request.get("extra_body"):
            request["extra_body"].pop("max_completion_tokens", None)
    return request


def capture_response(response):
    record = ATTEMPT.get()
    if record is None:
        return
    data = response if isinstance(response, dict) else response.model_dump() if hasattr(response, "model_dump") else {}
    choice = next(iter(data.get("choices") or []), {})
    message = choice.get("message") or {}
    raw = message.get("content")
    if raw is None and "message" in choice:
        raw = ""
    if isinstance(raw, str):
        capture_raw(record, raw)
    record["finish_reason"] = choice.get("finish_reason")
    record["refusal"] = bool(message.get("refusal"))
    usage = data.get("usage") or {}
    record["usage"] = {k: usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                       if isinstance(usage.get(k), (int, float))}
    details = usage.get("completion_tokens_details") or {}
    reasoning = details.get("reasoning_tokens")
    record["usage"]["reasoning_tokens"] = reasoning if isinstance(reasoning, (int, float)) else None
    record["usage"]["cached_tokens"] = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
    record["usage_available"] = bool(usage)


def capture_raw(record, raw):
    record.update(raw_response=raw[:RAW_LIMIT], raw_response_truncated=len(raw) > RAW_LIMIT,
                  raw_response_chars=len(raw), raw_response_sha256=hashlib.sha256(raw.encode("utf-8")).hexdigest())
    try:
        values = json.loads(raw).get("translations")
        record["actual_count"] = len(values) if isinstance(values, list) else None
    except (ValueError, AttributeError):
        record["actual_count"] = None


def storage(task):
    from scripts.core.services.translation_task_runtime import resolve_managed_output_path
    file = task.file_task
    root = Path(resolve_managed_output_path(file.output_folder_name, dest_root=file.dest_dir))
    folder = root / "probably-stolen-batch-diagnostics"
    from scripts.core.services.agent_game_output_service import _path_has_reparse
    if ((root.exists() and _path_has_reparse(root.parent, Path(root.name)))
            or (folder.exists() and _path_has_reparse(root, Path(folder.name)))):
        raise ValueError("Linked diagnostics directory")
    folder.mkdir(parents=True, exist_ok=True)
    if _path_has_reparse(root.parent, folder.relative_to(root.parent)):
        raise ValueError("Linked diagnostics directory")
    return folder


def save_attempt(task, record):
    path = storage(task) / ("attempt-" + uuid.uuid4().hex + ".json")
    # Successful responses need only usage and lengths; failures retain bounded evidence.
    if record.get("status") == "success":
        record = {k: v for k, v in record.items() if k != "raw_response"}
    with path.open("x", encoding="utf-8") as handle:
        json.dump(record, handle, ensure_ascii=False, indent=2)
    return str(path)


def cache_key(handler, prompt):
    from scripts.core.services.probably_stolen_batch_policy import VERSION
    parameters = handler._reasoning_request_parameters()
    payload = [VERSION, handler.provider_name, handler.model_id, parameters, prompt]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def cached_result(task, key):
    path = storage(task) / ("accepted-" + key + ".json")
    if path.is_symlink():
        raise ValueError("Linked batch cache")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        values = data["translations"]
        if data["source"] == task.texts and len(values) == len(task.texts) and all(isinstance(v, str) for v in values):
            return values
    except (OSError, ValueError, KeyError, TypeError):
        pass
    from .probably_stolen_incremental_cache import previous_values
    return previous_values(task, key, "accepted")


def save_result(task, key, values):
    root = storage(task)
    temporary = root / (uuid.uuid4().hex + ".tmp")
    temporary.write_text(json.dumps({"source": task.texts, "translations": values}, ensure_ascii=False), encoding="utf-8")
    temporary.replace(root / ("accepted-" + key + ".json"))


def split_record(task, key, *, save=False):
    path = storage(task) / ("split-" + key + ".json")
    if save:
        temporary = path.with_name(uuid.uuid4().hex + ".tmp")
        with temporary.open("x", encoding="utf-8") as handle:
            json.dump({"source": task.texts}, handle, ensure_ascii=False)
        temporary.replace(path)
        return True
    try:
        return not path.is_symlink() and json.loads(path.read_text(encoding="utf-8"))["source"] == task.texts
    except (OSError, ValueError, KeyError, TypeError):
        return False
