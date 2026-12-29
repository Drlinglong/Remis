"""Batch-local fuzzy scoring. All matching state dies with the current batch."""

import re
from collections import defaultdict

try:
    from rapidfuzz.distance import Levenshtein as _native_levenshtein
    from rapidfuzz.process import extractOne as _native_extract_one
except (ImportError, OSError):
    _native_levenshtein = None
    _native_extract_one = None


def _tokens(text: str, language: str) -> list[str]:
    if language in {"zh-CN", "zh-TW", "ja", "ko"}:
        return list(text)
    return re.findall(r"\w+", text.lower())


def _distance(left: str, right: str, limit: int) -> int:
    """Exact edit distance up to limit, otherwise return limit + 1."""
    if abs(len(left) - len(right)) > limit:
        return limit + 1
    previous = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        row = [i]
        for j, b in enumerate(right, 1):
            row.append(min(previous[j] + 1, row[-1] + 1, previous[j - 1] + (a != b)))
        if min(row) > limit:
            return limit + 1
        previous = row
    return previous[-1]


class BatchFuzzyMatcher:
    """Reuse word lookups while preserving legacy match scores and multiplicity."""

    def __init__(self, text: str, language: str):
        self.text = text
        self.language = language
        self.words = set(_tokens(text, language))
        self.by_length = defaultdict(list)
        for word in sorted(self.words):
            if len(word) >= 3:
                self.by_length[len(word)].append(word)
        self.matches = {}
        self.candidates_by_length = {}

    def _contains(self, word: str) -> bool:
        if len(word) < 2:
            return False
        if word in self.words:
            return True
        if len(word) < 3:
            return False
        if word not in self.matches:
            self.matches[word] = self._has_nearby_word(word)
        return self.matches[word]

    def _has_nearby_word(self, word: str) -> bool:
        size = len(word)
        limit = max(1, size // 4)
        if size not in self.candidates_by_length:
            self.candidates_by_length[size] = [
                candidate
                for length in range(size - limit, size + limit + 1)
                for candidate in self.by_length.get(length, ())
            ]
        candidates = self.candidates_by_length[size]
        if _native_extract_one is not None:
            return _native_extract_one(
                word, candidates, scorer=_native_levenshtein.distance, score_cutoff=limit,
            ) is not None
        return any(_distance(word, candidate, limit) <= limit for candidate in candidates)

    def confidence(self, term: str) -> float | None:
        tokens = _tokens(term, self.language)
        if not tokens:
            return None
        if len(tokens) == 1:
            # Preserve the existing whole-text comparison until a separate recall change.
            if min(len(term), len(self.text)) < 3:
                return None
            limit = max(1, len(term) // 4)
            if abs(len(term) - len(self.text)) > limit:
                return None
            distance = (
                _native_levenshtein.distance(term, self.text, score_cutoff=limit)
                if _native_levenshtein is not None
                else _distance(term, self.text, limit)
            )
            return 0.6 - (distance / limit) * 0.3 if distance <= limit else None
        ratio = sum(self._contains(word) for word in tokens) / len(tokens)
        return 0.3 + (ratio * 0.3) if ratio > 0.5 else None
