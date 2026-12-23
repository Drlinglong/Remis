"""Conservative loop checks for completed ordinary translation responses."""
import re
from collections import Counter

from scripts.utils.game_format_contract import parse_format_structure


# Bound both the period and the number of regex backreferences. Do not search
# arbitrary-length substrings of a potentially very large malformed response.
_RUN = re.compile(r"(.{1,96}?)\1{5}", re.DOTALL)
_MIN_CHARS = 48
_WHITESPACE = re.compile(r"[ \t\r\n]{4096}")


def _has_text_loop(text: str, min_chars: int = _MIN_CHARS) -> bool:
    if len(text) < min_chars:
        return False
    for match in _RUN.finditer(text):
        unit = match[1]
        if not any(ch.isalnum() for ch in unit):
            continue
        length = len(unit)
        copies = max(6, (min_chars + length - 1) // length)
        if text.startswith(unit * copies, match.start()):
            return True
    return False


def malformed_loop(raw: str) -> bool:
    """Classify an already rejected, usually truncated, JSON response."""
    return bool(_WHITESPACE.search(raw)) or _has_text_loop(raw)


def _runtime_loop(source: str, translation: str, game_id: str) -> bool:
    # Only parse plausible candidates. Count exact runtime tokens, never formatting tags.
    if not game_id or (translation.count("[") < 6 and translation.count("$") < 12):
        return False
    counts = Counter(t.raw for t in parse_format_structure(translation, game_id).runtime_tokens)
    candidates = [t for t, n in counts.items() if n >= 6 and t.startswith(("[", "$"))]
    if not candidates:
        return False
    original = Counter(t.raw for t in parse_format_structure(source, game_id).runtime_tokens)
    return any(counts[t] >= max(original[t] + 5, original[t] * 4) for t in candidates)


def repeated_translation(source: str, translation: str, game_id: str = "") -> bool:
    """Compare one aligned pair. Never infer a loop from equal neighboring labels."""
    if source == translation:
        return False
    if _WHITESPACE.search(translation) and not _WHITESPACE.search(source):
        return True
    if _has_text_loop(translation) and not _has_text_loop(source, min_chars=6):
        return True
    return _runtime_loop(source, translation, game_id)
