"""Observe model boundaries without changing the request or provider result."""

from collections.abc import Mapping
from contextlib import contextmanager
from time import monotonic
from uuid import uuid4

from scripts.core.translation_diagnostics import active, record


_TRANSPORT_FIELDS = frozenset({
    "api_key", "apikey", "x_api_key", "authorization", "auth", "credential", "credentials",
    "api_token", "access_token", "refresh_token", "secret", "client_secret", "password",
    "header", "headers", "extra_headers", "http_options", "sdk_http_response", "cookies",
    "extra_query", "timeout", "base_url", "api_url", "provider_config", "provider_config_snapshot",
})
_USAGE_FIELDS = frozenset({"usage", "usage_metadata", "usageMetadata", "prompt_eval_count", "eval_count"})
_FINISH_REASONS = frozenset({
    "stop", "length", "tool_calls", "content_filter", "function_call", "end_turn",
    "max_tokens", "stop_sequence", "tool_use", "pause_turn", "refusal", "safety",
    "recitation", "blocklist", "prohibited_content", "spii", "malformed_function_call",
})


def _json_body(value, excluded=frozenset()):
    if isinstance(value, Mapping):
        return {
            key: _json_body(field, excluded)
            for key, field in value.items()
            if isinstance(key, str) and key not in excluded
            and key.casefold().replace("-", "_") not in _TRANSPORT_FIELDS
        }
    if isinstance(value, (list, tuple)):
        return [_json_body(item, excluded) for item in value]
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    dump = getattr(value, "model_dump", None)
    if not callable(dump):
        return None
    return _json_body(dump(mode="json", exclude=_TRANSPORT_FIELDS | excluded, warnings=False), excluded)


def _value(data, name):
    return data.get(name) if isinstance(data, Mapping) else getattr(data, name, None)


def _number(data, *fields):
    for field in fields:
        value = _value(data, field)
        if type(value) in (int, float) and value >= 0:
            return value
    return None


def _usage_values(response):
    usage = _value(response, "usage") or _value(response, "usage_metadata")
    numbers = {
        "input_tokens": _number(usage, "input_tokens", "prompt_tokens", "prompt_token_count"),
        "output_tokens": _number(usage, "output_tokens", "completion_tokens", "candidates_token_count"),
        "total_tokens": _number(usage, "total_tokens", "total_token_count"),
        "reasoning_tokens": _number(usage, "reasoning_tokens", "thoughts_token_count"),
        "cached_input_tokens": _number(usage, "cache_read_input_tokens", "cached_content_token_count"),
        "cache_write_tokens": _number(usage, "cache_creation_input_tokens"),
        "provider_reported_cost": _number(usage, "cost"),
    }
    output_details = _value(usage, "output_tokens_details") or _value(usage, "completion_tokens_details")
    input_details = _value(usage, "input_tokens_details") or _value(usage, "prompt_tokens_details")
    for key, value in (
        ("reasoning_tokens", _number(output_details, "reasoning_tokens")),
        ("cached_input_tokens", _number(input_details, "cached_tokens")),
        ("cache_write_tokens", _number(input_details, "cache_write_tokens")),
        ("input_tokens", _number(response, "prompt_eval_count")),
        ("output_tokens", _number(response, "eval_count")),
    ):
        if value is not None:
            numbers[key] = value
    return {key: value for key, value in numbers.items() if value is not None}


def _response_metadata(response):
    data = {}
    model = _value(response, "model") or _value(response, "model_version")
    if isinstance(model, str):
        data["response_model"] = model
    status = _value(response, "status")
    if status in ("completed", "incomplete", "failed", "cancelled", "queued", "in_progress"):
        data["response_status"] = status
    choices = _value(response, "choices") or _value(response, "candidates") or []
    first = choices[0] if isinstance(choices, (list, tuple)) and choices else None
    reason = _value(first, "finish_reason") or _value(response, "stop_reason") or _value(response, "done_reason")
    if isinstance(reason, str) and reason.casefold() in _FINISH_REASONS:
        data["finish_reason"] = reason.casefold()
    return data


def _record_response(metadata, response, elapsed_seconds):
    try:
        response_metadata = _response_metadata(response)
    except Exception:
        response_metadata = {}
    try:
        if active("payloads"):
            body = _json_body(response, frozenset() if active("usage") else _USAGE_FIELDS)
            if body is not None:
                record("payloads", "provider_response", **metadata, body=body)
    except Exception:
        record("events", "diagnostic_serialization_failed", **metadata, stage="response")
    if active("usage"):
        try:
            usage = _usage_values(response)
            record("usage", "provider_usage", **metadata, **response_metadata,
                   usage_reported=bool(usage), **usage)
        except Exception:
            record("events", "diagnostic_serialization_failed", **metadata, stage="usage")
    record("events", "provider_response", **metadata, **response_metadata, elapsed_seconds=elapsed_seconds)


def _record_request(metadata, body):
    try:
        if active("payloads"):
            record("payloads", "provider_request", **metadata, body=_json_body(body))
        record("events", "provider_request", **metadata)
    except Exception:
        record("events", "diagnostic_serialization_failed", **metadata, stage="request")


@contextmanager
def provider_request(provider: str, endpoint: str, body: dict):
    """Yield a response recorder scoped to a request, including failed requests."""
    enabled = any(active(category) for category in ("events", "usage", "payloads"))
    if not enabled:
        yield lambda response: None
        return

    model = body.get("model")
    metadata = {"provider": provider, "endpoint": endpoint, "request_id": uuid4().hex}
    if isinstance(model, str):
        metadata["model"] = model
    _record_request(metadata, body)
    started = monotonic()
    try:
        yield lambda response: _record_response(metadata, response, round(monotonic() - started, 3))
    except Exception as error:
        status = _number(error, "status_code", "upstream_status", "code")
        if status is None:
            status = _number(getattr(error, "response", None), "status_code")
        record("events", "provider_error", **metadata, error_type=type(error).__name__,
               status_code=status, elapsed_seconds=round(monotonic() - started, 3))
        raise


def chat_completion(client, provider: str, **kwargs):
    body = kwargs
    extra_body = kwargs.get("extra_body")
    if isinstance(extra_body, Mapping):
        body = {key: value for key, value in kwargs.items() if key != "extra_body"}
        body.update(extra_body)
    with provider_request(provider, "chat.completions", body) as received:
        response = client.chat.completions.create(**kwargs)
        received(response)
    return response
