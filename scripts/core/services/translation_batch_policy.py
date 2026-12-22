"""Deterministic source windows shared by translation planning and execution."""
from scripts.app_settings import CHUNK_SIZE, LOCAL_LLM_CHUNK_SIZE, OLLAMA_CHUNK_SIZE
from scripts.core.local_providers import LOCAL_OPENAI_PROVIDERS
from scripts.core.services import probably_stolen_batch_policy as stolen


SOURCE_BUDGET = 6000


def get_chunk_size_for_provider(selected_provider, batch_size_limit=None, game_profile=None):
    """An explicit entry limit wins, subject to adapter-specific ceilings."""
    if stolen.enabled(game_profile or {}):
        return min(stolen.MAX_ENTRIES, max(1, int(batch_size_limit or stolen.MAX_ENTRIES)))
    if batch_size_limit:
        return max(1, int(batch_size_limit))
    if selected_provider == "ollama":
        return OLLAMA_CHUNK_SIZE
    if selected_provider in LOCAL_OPENAI_PROVIDERS:
        return LOCAL_LLM_CHUNK_SIZE
    return CHUNK_SIZE


def estimate_source_tokens(text: str) -> int:
    """Estimate a numbered JSON string, excluding instructions, glossary and context."""
    # Quarter-token units. English costs one per character, CJK four.
    units = len(text)
    if not text.isascii():
        units += 3 * (len(text) - len(text.encode("ascii", "ignore")))
    # Extra weight for game syntax and characters escaped by JSON.
    units += sum(text.count(ch) for ch in '[]_$#@|."\\\n\r\t')
    return 5 + (units + 3) // 4


def spans(texts, count_limit, profile):
    """Greedy half-open ranges. An oversized entry is always sent intact on its own."""
    if stolen.enabled(profile):
        return stolen.spans(texts, count_limit, profile)
    limit = max(1, int(count_limit))
    ranges = []
    start = used = 0
    for index, text in enumerate(texts):
        cost = estimate_source_tokens(text)
        if index > start and (index - start >= limit or used + cost > SOURCE_BUDGET):
            ranges.append((start, index))
            start, used = index, 0
        used += cost
    if start < len(texts):
        ranges.append((start, len(texts)))
    return ranges


def file_spans(file_task, override):
    limit = get_chunk_size_for_provider(file_task.provider_name, override, file_task.game_profile)
    return spans(file_task.texts_to_translate, limit, file_task.game_profile or {})
