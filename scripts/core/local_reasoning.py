"""Known request-level reasoning controls for local engines and model families."""

import re

STRATA_REFERENCE = "https://github.com/Niko1221/Strata/blob/main/docs/DETAILS.md#thinking"
BASALT_REFERENCE = "https://github.com/jesdga95/basalt/blob/main/serve/models/qwen4_encoding.py"
FLASH_NEXT_REFERENCE = "https://huggingface.co/Qwen/Qwen3.8-Flash-Next"

_QWEN4 = re.compile(r"(?<![a-z0-9])qwen[-_. ]?4(?![a-z0-9])", re.IGNORECASE)
_FLASH_NEXT = re.compile(r"(?<![a-z0-9])qwen[-_ ]?3[._-]8[-_ ]flash[-_ ]next(?![a-z0-9])", re.IGNORECASE)


def local_reasoning_capability(engine: str, model: str) -> dict | None:
    if engine not in {"strata", "basalt"}:
        return None
    if _QWEN4.search(model):
        levels, default = ("none", "low", "high", "xhigh"), "high"
        source = STRATA_REFERENCE if engine == "strata" else BASALT_REFERENCE
    elif _FLASH_NEXT.search(model):
        # This template has no native 'high' tier; do not assume off works on every pack.
        levels, default = ("low", "medium", "xhigh"), "xhigh"
        source = FLASH_NEXT_REFERENCE
    else:
        return None
    return {
        "presets": {level: {"reasoning_effort": level} for level in levels},
        "default_preset": default,
        "source_url": source,
        "reviewed_at": "2026-12-11",
    }
