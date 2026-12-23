"""Classify provider failures that cannot succeed on a batch retry."""

from __future__ import annotations

import json
from typing import Any, Optional


CONTEXT_LENGTH_CODE = "context_length_exceeded"
FATAL_STATUS_CODES = {400, 401, 403, 404, 422}
FATAL_ERROR_CODES = {
    "authentication_error",
    "forbidden",
    "invalid_api_key",
    "invalid_model",
    "model_not_found",
    "permission_denied",
    "unknown_model",
    "unsupported_model",
}
FATAL_MESSAGE_MARKERS = (
    "api key is invalid",
    "authentication failed",
    "authentication_error",
    "does not exist or you do not have access",
    "forbidden",
    "incorrect api key",
    "invalid api key",
    "invalid model",
    "invalid_api_key",
    "model does not exist",
    "model is not available",
    "model not found",
    "model_not_found",
    "no such model",
    "permission denied",
    "permission_denied",
    "unknown model",
    "unsupported model",
)


class ProviderContextLengthError(RuntimeError):
    """A provider rejected the size of the input context."""

    def __init__(self, status_code: Optional[int] = None):
        self.status_code = status_code
        super().__init__("Provider context length exceeded.")


class ProviderFatalError(RuntimeError):
    """A provider/configuration failure that must abort the translation run."""

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        status_code: Optional[int] = None,
        reason_code: str = "provider_invalid_request",
    ):
        self.provider = provider
        self.status_code = status_code
        self.reason_code = reason_code
        super().__init__(message)


def _reason_code(status_code: Optional[int], error_code: str, message: str) -> str:
    if status_code == 401 or error_code in {"authentication_error", "invalid_api_key"} or any(
        marker in message
        for marker in ("api key is invalid", "authentication failed", "incorrect api key", "invalid api key")
    ):
        return "provider_authentication_failed"
    if status_code == 403 or error_code in {"forbidden", "permission_denied"} or any(
        marker in message for marker in ("forbidden", "permission denied", "permission_denied")
    ):
        return "provider_forbidden"
    if error_code in {"invalid_model", "model_not_found", "unknown_model", "unsupported_model"} or any(
        marker in message
        for marker in (
            "invalid model",
            "model does not exist",
            "model is not available",
            "model not found",
            "model_not_found",
            "no such model",
            "unknown model",
            "unsupported model",
        )
    ):
        return "provider_invalid_model"
    return "provider_invalid_request"


def provider_failure_task_fields(error: BaseException) -> dict[str, str]:
    """Return stable user-facing task metadata for a fatal provider failure."""

    if not isinstance(error, ProviderFatalError):
        return {}
    messages = {
        "provider_authentication_failed": "Provider authentication failed. Check the API key in Remis Settings.",
        "provider_forbidden": "Provider access was forbidden. Check account and model permissions.",
        "provider_invalid_model": "The selected model is invalid or unavailable. Select a loaded or supported model.",
        "provider_invalid_request": "The provider rejected this request as non-recoverable. Check provider settings.",
    }
    return {
        "attention_reason_code": error.reason_code,
        "attention_reason": messages[error.reason_code],
    }


def _status_code(error: BaseException) -> Optional[int]:
    candidates: list[Any] = [
        getattr(error, "status_code", None),
        getattr(getattr(error, "response", None), "status_code", None),
    ]
    for value in candidates:
        try:
            if value is not None:
                return int(value)
        except (TypeError, ValueError):
            continue
    return None


def _error_code(error: BaseException) -> str:
    body = getattr(error, "body", None)
    nested_error = body.get("error") if isinstance(body, dict) else None
    for source in (error, nested_error, body, getattr(error, "error", None)):
        if isinstance(source, dict):
            value = source.get("code") or source.get("type")
        else:
            value = getattr(source, "code", None) or getattr(source, "type", None)
        if value:
            return str(value).strip().lower()
    return ""


def is_context_length_error(error: BaseException) -> bool:
    """Recognize a size rejection across raw SDK errors and safe wrappers."""
    if isinstance(error, ProviderContextLengthError):
        return True
    if isinstance(error, ProviderFatalError):
        return False

    status_code = _status_code(error)
    if status_code not in (None, 400):
        return False
    error_code = _error_code(error)
    if error_code == CONTEXT_LENGTH_CODE:
        return True
    if status_code is not None or error_code in FATAL_ERROR_CODES:
        return False

    # Older local adapters can report the size failure without a status or code.
    message = " ".join(str(error).lower().split())
    return (
        ("context size has been exceeded" in message or "context length" in message)
        and not any(marker in message for marker in FATAL_MESSAGE_MARKERS)
    )


def classify_provider_fatal_error(
    error: BaseException,
    *,
    provider: str,
) -> Optional[ProviderFatalError]:
    """Return a run-fatal wrapper for non-retryable provider failures."""

    if isinstance(error, ProviderFatalError):
        return error

    if is_context_length_error(error):
        return None

    status_code = _status_code(error)
    error_code = _error_code(error)
    message = str(error).strip() or type(error).__name__
    normalized_message = " ".join(message.lower().split())
    fatal = (
        status_code in FATAL_STATUS_CODES
        or error_code in FATAL_ERROR_CODES
        or any(marker in normalized_message for marker in FATAL_MESSAGE_MARKERS)
    )
    if not fatal:
        return None

    return ProviderFatalError(
        message,
        provider=provider,
        status_code=status_code,
        reason_code=_reason_code(status_code, error_code, normalized_message),
    )


def raise_safe_provider_fatal_error(error: BaseException, *, provider: str) -> None:
    """Strip provider response bodies before logging or propagating fatal errors."""
    fatal = classify_provider_fatal_error(error, provider=provider)
    if fatal is not None:
        message = provider_failure_task_fields(fatal)["attention_reason"]
        raise ProviderFatalError(
            message, provider=fatal.provider, status_code=fatal.status_code,
            reason_code=fatal.reason_code,
        ) from None


def raise_for_status_with_detail(response: Any, limit: int = 300) -> None:
    """Like ``raise_for_status`` but keep the provider's bounded error message.

    Raw HTTP adapters otherwise lose the body that says which request field was
    refused, which the structured-output capability fallback needs.
    """
    import requests

    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        detail = ""
        try:
            payload = response.json()
            error = payload.get("error") if isinstance(payload, dict) else None
            detail = error.get("message", "") if isinstance(error, dict) else str(error or "")
        except Exception:
            detail = getattr(response, "text", "") or ""
        # The upstream body can echo supplied text or credentials. Keep only
        # the capability signal needed by the schema dispatcher, never its body.
        schema_rejected = any(field in str(detail).casefold() for field in (
            "response_format", "json_schema", "response_schema", "response_json_schema",
            "output_config", "output_format", "structured output", "structured_output",
            "generaterequest.format", "format of type",
        ))
        message = (
            "Provider rejected structured output schema."
            if schema_rejected else f"Provider HTTP request failed ({response.status_code})."
        )
        raise requests.HTTPError(message, response=response) from None


def raise_safe_provider_request_error(error: BaseException, *, provider: str) -> None:
    """Preserve retry classification without exposing upstream exception bodies."""
    if isinstance(error, json.JSONDecodeError):
        raise json.JSONDecodeError("Invalid provider response JSON", "", 0) from None
    if is_context_length_error(error):
        raise ProviderContextLengthError(_status_code(error)) from None
    raise_safe_provider_fatal_error(error, provider=provider)
    status = _status_code(error)
    message = f"Provider request failed ({type(error).__name__}, status={status})."
    wrapped = RuntimeError(message)
    wrapped.status_code = status
    raise wrapped from None
