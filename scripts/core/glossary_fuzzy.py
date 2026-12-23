"""Batch-local fuzzy scoring. All matching state dies with the current batch."""

import re
from collections import defaultdict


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

    def _contains(self, word: str) -> bool:
        if len(word) < 2:
            return False
        if word in self.words:
            return True
        if len(word) < 3:
            return False
        if word not in self.matches:
            limit = max(1, len(word) // 4)
            self.matches[word] = any(
                _distance(word, other, limit) <= limit
                for length in range(len(word) - limit, len(word) + limit + 1)
                for other in self.by_length.get(length, ())
            )
        return self.matches[word]

    def confidence(self, term: str) -> float | None:
        tokens = _tokens(term, self.language)
        if not tokens:
            return None
        if len(tokens) == 1:
            # Preserve the existing whole-text comparison until a separate recall change.
            if min(len(term), len(self.text)) < 3:
                return None
            limit = max(1, len(term) // 4)
            distance = _distance(term, self.text, limit)
            return 0.6 - (distance / limit) * 0.3 if distance <= limit else None
        ratio = sum(self._contains(word) for word in tokens) / len(tokens)
        return 0.3 + (ratio * 0.3) if ratio > 0.5 else None
