"""Deterministic, game-scoped batching; budgets are estimates, not billed tokens."""
import json

from scripts.core.copilot.context_budget import estimate_tokens

VERSION = "probably-stolen-terminology-batches-v4"
MAX_ENTRIES = 60
SOURCE_TOKENS = 1000
PROMPT_TOKENS = 4000
OUTPUT_TOKENS = None
MAX_SPLIT_DEPTH = 3


def enabled(profile):
    return profile.get("id") == "probably_stolen"


def source_tokens(texts):
    return estimate_tokens(json.dumps(texts, ensure_ascii=False, separators=(",", ":")))


def spans(texts, count_limit, profile):
    """Keep entries intact and stable; an oversized singleton is rejected before API use."""
    limit = max(1, int(count_limit))
    if not enabled(profile):
        return [(i, min(i + limit, len(texts))) for i in range(0, len(texts), limit)]
    limit = min(limit, MAX_ENTRIES)
    result, start = [], 0
    while start < len(texts):
        end = start + 1
        while end < len(texts) and end - start < limit:
            if source_tokens(texts[start:end + 1]) > SOURCE_TOKENS:
                break
            end += 1
        result.append((start, end))
        start = end
    return result


def checkpoint_policy():
    from scripts.core.game_adapters.probably_stolen_syntax import SYNTAX_VERSION
    return {"version": VERSION, "max_entries": MAX_ENTRIES,
            "source_tokens": SOURCE_TOKENS, "prompt_tokens": PROMPT_TOKENS,
            "estimator": "mixed-cjk-1.35-other-3.2-v1", "output_tokens": OUTPUT_TOKENS,
            "syntax_version": SYNTAX_VERSION}


def file_spans(file_task, override, normal_count):
    limit = override or (MAX_ENTRIES if enabled(file_task.game_profile) else normal_count)
    return spans(file_task.texts_to_translate, limit, file_task.game_profile)
