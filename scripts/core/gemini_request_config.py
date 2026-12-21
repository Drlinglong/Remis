"""Extend the Google SDK config for reasoning levels absent from its enum."""

from typing import Any


def gemini_sdk_config(config: dict[str, Any]) -> dict[str, Any]:
    thinking = config.get("thinking_config") or {}
    if str(thinking.get("thinking_level", "")).upper() != "XHIGH":
        return config

    # GenerateContent accepts XHIGH even when the installed SDK enum lacks it.
    # HttpOptions.extra_body uses the service's JSON field names.
    config = dict(config)
    remaining_thinking = {key: value for key, value in thinking.items() if key != "thinking_level"}
    config.pop("thinking_config")
    if remaining_thinking:
        config["thinking_config"] = remaining_thinking
    http_options = dict(config.get("http_options") or {})
    extra_body = dict(http_options.get("extra_body") or {})
    generation = dict(extra_body.get("generationConfig") or {})
    thinking_body = dict(generation.get("thinkingConfig") or {})
    thinking_body.pop("thinking_level", None)
    generation["thinkingConfig"] = {**thinking_body, "thinkingLevel": "XHIGH"}
    http_options["extra_body"] = {**extra_body, "generationConfig": generation}
    config["http_options"] = http_options
    return config
