"""Batch translation output envelope shared by every provider adapter.

Ordinary translations use [request-local ID, text] pairs. Repair and historical
recipes keep their own envelopes. All providers are validated locally.
Content checks (tokens, formatting, review findings) remain separate.
"""

import json
from contextlib import contextmanager
from contextvars import ContextVar
from typing import NoReturn

from scripts.core.provider_structured_output import batch_translation_output_mode
from scripts.core.provider_errors import is_context_length_error, raise_safe_provider_request_error
from scripts.core.translation_diagnostics import record
from scripts.core.translation_repetition import malformed_loop

BATCH_ENVELOPE_SYSTEM_PROMPT = (
    "You are a professional translator for game mods. Return a JSON object "
    "with a translations array in input order. This output envelope supersedes "
    "any instruction requesting a bare array; preserve all translation rules."
)

_SCHEMA_REJECTION_MARKERS = (
    "response_format", "json_schema", "response_schema", "response_json_schema",
    "output_config", "output_format", "structured output", "structured_output",
    "schema", "format",
)
_SCHEMA_REJECTION_STATUS = frozenset({400, 404, 415, 422, 501})


class TranslationContractError(ValueError):
    """A provider answered, but the answer violates the batch envelope."""


# The same provider hooks serve ordinary translation, repairs and game-specific
# workflows. Keep the choice local to the calling task, never on a shared handler.
_indexed = ContextVar("indexed_translation", default=False)
_OLD_RULE = "1. Return a single JSON array of strings matching input length exactly ({chunk_size} items)."
_RESOURCE_RULE = "Return one JSON array of exactly {chunk_size} strings."
_PAIR_RULE = (
    '1. Return only a JSON object with a "translations" array of {chunk_size} pairs in input order. '
    'Each pair is [integer ID, "translated text"]. Use every input ID from 1 to {chunk_size} '
    'exactly once. No other fields or markdown.'
)


@contextmanager
def indexed_translation():
    token = _indexed.set(True)
    try:
        yield
    finally:
        _indexed.reset(token)


def batch_format_template(template: str) -> str:
    """Adapt only the format template, before interpolation of untrusted source values."""
    if not _indexed.get():
        return template
    if _OLD_RULE in template:
        return template.replace(_OLD_RULE, _PAIR_RULE)
    if _RESOURCE_RULE in template:
        return template.replace(_RESOURCE_RULE, _PAIR_RULE).replace(
            "Do not emit Lua,\nJSON objects, filenames or resource keys.",
            "Do not emit Lua, filenames or resource keys.",
        )
    return template + "\nRequired output format (overrides earlier output instructions):\n" + _PAIR_RULE


def _pair_items(count: int, bounds: bool) -> dict:
    number = {"type": "integer"}
    pair = {"type": "array", "items": {"anyOf": [number, {"type": "string"}]}}
    if bounds:
        number.update(minimum=1, maximum=count)
        pair.update(minItems=2, maxItems=2)
    return pair


def _validated_count(expected_count: int) -> int:
    if type(expected_count) is not int or expected_count < 1:
        raise ValueError("Translation count must be a positive integer")
    return expected_count


def translation_batch_schema(expected_count: int, *, count_bounds: bool = True) -> dict:
    """Plain JSON Schema for the envelope; omit bounds where a provider rejects them."""
    _validated_count(expected_count)
    from scripts.core.services.probably_stolen_entry_contract import active_ids, schema
    if active_ids() is not None:
        return schema(active_ids(), count_bounds)
    item = _pair_items(expected_count, count_bounds) if _indexed.get() else {"type": "string"}
    items = {"type": "array", "items": item}
    if count_bounds:
        items.update(minItems=expected_count, maxItems=expected_count)
    return {
        "type": "object",
        "properties": {"translations": items},
        "required": ["translations"],
        "additionalProperties": False,
    }


def translation_response_format(expected_count: int) -> dict:
    """OpenAI-compatible ``response_format`` (OpenAI, OpenRouter, LM Studio, vLLM)."""
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "translation_batch_pairs_v2" if _indexed.get() else "translation_batch_v1",
            "strict": True,
            "schema": translation_batch_schema(expected_count),
        },
    }


def anthropic_output_config(expected_count: int) -> dict:
    """Anthropic ``output_config.format``; array length bounds are checked locally."""
    return {"format": {
        "type": "json_schema",
        "schema": translation_batch_schema(expected_count, count_bounds=False),
    }}


def gemini_generation_config(expected_count: int) -> dict:
    """google-genai ``GenerateContentConfig`` fields for native JSON output."""
    return {
        "response_mime_type": "application/json",
        "response_json_schema": translation_batch_schema(expected_count),
    }


def _reject_pair(code: str) -> NoReturn:
    record("events", "batch_validation_failed", phase="output_envelope", code=code)
    raise TranslationContractError(f"Invalid indexed translation response ({code})")


def _unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        _reject_pair("duplicate_field")
    return result


def _unwrap_prompt_response(raw: str) -> str:
    """Allow only unambiguous wrappers from providers without native schemas."""
    if not isinstance(raw, str):
        _reject_pair("invalid_json")
    # Preserve a malformed object's whitespace tail for loop diagnostics.
    if raw.lstrip().startswith("{"):
        return raw
    raw = raw.strip()
    if raw.startswith("```") and raw.endswith("```"):
        raw = raw[3:-3].strip()
        if raw[:4].lower() == "json":
            raw = raw[4:].lstrip()
    if raw.startswith("[") and raw.endswith("]"):
        return '{"translations":' + raw + '}'
    return raw


def parse_indexed_response(raw: str, expected_count: int) -> list[str]:
    """Check a complete bijection before returning anything in original input order."""
    _validated_count(expected_count)
    if not isinstance(raw, str):
        _reject_pair("invalid_json")
    try:
        obj = json.loads(raw, object_pairs_hook=_unique_fields)
    except (json.JSONDecodeError, RecursionError):
        if malformed_loop(raw):
            _reject_pair("repeated_output")
        _reject_pair("invalid_json")
    if not isinstance(obj, dict) or set(obj) != {"translations"}:
        _reject_pair("invalid_shape")
    pairs = obj["translations"]
    if not isinstance(pairs, list) or len(pairs) != expected_count:
        _reject_pair("invalid_count")
    ordered = {}
    string_ids = 0
    for pair in pairs:
        if not isinstance(pair, list) or len(pair) != 2 or not isinstance(pair[1], str):
            _reject_pair("invalid_pair")
        index, text = pair
        # Accept only the canonical decimal spelling of a possible local ID.
        if (type(index) is str and len(index) <= len(str(expected_count))
                and index.isascii() and index.isdecimal() and index[0] != "0"):
            index = int(index)
            string_ids += 1
        if type(index) is not int or not 1 <= index <= expected_count:
            _reject_pair("invalid_id")
        if index in ordered:
            _reject_pair("duplicate_id")
        ordered[index] = text
    if string_ids:
        record("events", "batch_string_ids_normalized", count=string_ids)
    return [ordered[index] for index in range(1, expected_count + 1)]


def validate_native_envelope(raw: str, expected_count: int) -> None:
    """The ordinary batch runner decodes pairs once, after either transport."""
    if not _indexed.get():
        validate_translation_response(raw, expected_count)


def validate_translation_response(raw: str, expected_count: int) -> list[str]:
    """Reject malformed envelopes before the legacy repair parser can hide them."""
    from scripts.core.services.probably_stolen_entry_contract import active_ids, validate_response
    if active_ids() is not None:
        return validate_response(raw, active_ids())
    try:
        payload = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        record("events", "batch_validation_failed", phase="output_envelope", code="invalid_json")
        raise TranslationContractError(f"Structured translation response is not JSON: {exc}") from exc
    if not isinstance(payload, dict) or set(payload) != {"translations"}:
        record("events", "batch_validation_failed", phase="output_envelope", code="invalid_shape")
        raise TranslationContractError("Structured translation response must contain only translations")
    values = payload["translations"]
    if (
        not isinstance(values, list)
        or len(values) != expected_count
        or any(not isinstance(value, str) for value in values)
    ):
        record("events", "batch_validation_failed", phase="output_envelope", code="invalid_type_or_count",
               expected_count=expected_count, actual_count=len(values) if isinstance(values, list) else None)
        raise TranslationContractError("Structured translation response has invalid types or item count")
    return values


def _status_code(exc: Exception):
    for candidate in (exc, getattr(exc, "response", None)):
        for attribute in ("status_code", "code", "status"):
            value = getattr(candidate, attribute, None)
            if isinstance(value, int):
                return value
    return None


def is_schema_capability_rejection(exc: Exception) -> bool:
    """True only when the request itself was refused for its output-format field.

    Contract violations, transport failures, rate limits and server errors are
    never treated as a missing capability, so they cannot trigger a downgrade.
    """
    if isinstance(exc, (TranslationContractError, json.JSONDecodeError)) or is_context_length_error(exc):
        return False
    message = str(exc).casefold()
    if not any(marker in message for marker in _SCHEMA_REJECTION_MARKERS):
        return False
    if isinstance(exc, TypeError) or exc.__class__.__name__ == "ValidationError":
        return True  # The installed SDK cannot express the schema field.
    return _status_code(exc) in _SCHEMA_REJECTION_STATUS


def call_batch_with_contract(handler, client, prompt: str, expected_count: int) -> str:
    """Dispatch a batch request through the provider's native schema when available.

    A handler opts in by implementing ``_call_schema_batch_api`` and being listed
    in ``provider_structured_output``. A capability rejection disables the schema
    for that handler and resends prompt-only JSON once; any other failure,
    including an invalid envelope, propagates to the batch retry loop.
    """
    schema_call = getattr(handler, "_call_schema_batch_api", None)
    provider = getattr(handler, "provider_name", None)
    rejection_flag = "_pair_schema_rejected" if _indexed.get() else "_batch_schema_rejected"
    if (
        schema_call is not None
        and batch_translation_output_mode(provider) != "prompt_json_with_local_validation"
        and not getattr(handler, rejection_flag, False)
    ):
        try:
            raw = schema_call(client, prompt, expected_count)
        except Exception as exc:
            if not is_schema_capability_rejection(exc):
                raise_safe_provider_request_error(exc, provider=provider or "unknown")
            setattr(handler, rejection_flag, True)
            record("events", "provider_schema_fallback", provider=provider, status_code=_status_code(exc))
            handler.logger.warning(
                "Provider %s rejected the batch JSON schema (%s); "
                "falling back to prompt-only JSON with local validation.",
                provider, type(exc).__name__,
            )
        else:
            from scripts.core.services.probably_stolen_batch_diagnostics import ATTEMPT
            if not (ATTEMPT.get() or {}).get("validate_entries_individually"):
                validate_native_envelope(raw, expected_count)
            return raw
    raw = handler._call_api(client, prompt)
    return _unwrap_prompt_response(raw) if _indexed.get() else raw
