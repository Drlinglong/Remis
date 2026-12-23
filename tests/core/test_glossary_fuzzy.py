from itertools import product

import pytest

from scripts.core import glossary_fuzzy
from scripts.core.glossary_fuzzy import BatchFuzzyMatcher, _distance
from scripts.core.glossary_manager import GlossaryManager


def reference_distance(left, right):
    row = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        prev, row = row, [i]
        for j, b in enumerate(right, 1):
            row.append(min(prev[j - 1] + (a != b), prev[j] + 1, row[-1] + 1))
    return row[-1]


def test_distance_threshold_does_not_drop_any_valid_match():
    words = ["".join(chars) for n in range(5) for chars in product("ax", repeat=n)]
    for a, b in product(words, repeat=2):
        exact = reference_distance(a, b)
        for threshold in range(3):
            result = _distance(a, b, threshold)
            assert (result == exact if exact <= threshold else result > threshold)


@pytest.mark.parametrize("source, term", [
    ("aluminum", "aluminium"), ("military unit", "military units"),
    ("subject", "subjects"), ("colour", "color"),
])
def test_preserves_spelling_variants_and_strict_mode(source, term):
    manager = GlossaryManager()
    manager.in_memory_glossary = {"entries": [
        {"entry_id": "term", "translations": {"en": term, "zh-CN": "测试"}}
    ]}
    manager.set_fuzzy_matching_mode("loose")
    assert manager.extract_relevant_terms([source], "en", "zh-CN")[0]["match_type"] == "fuzzy"
    manager.set_fuzzy_matching_mode("strict")
    assert manager.extract_relevant_terms([source], "en", "zh-CN") == []


def test_lookup_reuse_is_batch_local(monkeypatch):
    calls = []
    original = glossary_fuzzy._distance

    def record(left, right, limit):
        calls.append((left, right))
        return original(left, right, limit)

    monkeypatch.setattr(glossary_fuzzy, "_distance", record)
    batch = BatchFuzzyMatcher("colour colour mine", "en")
    assert batch.confidence("color mine") == 0.6
    assert batch.confidence("color color mine") == 0.6
    assert calls.count(("color", "colour")) == 1
    assert BatchFuzzyMatcher("mine", "en").confidence("color mine") is None


def test_preserves_threshold_and_language_specific_tokenization():
    assert BatchFuzzyMatcher("short", "en").confidence("short word") is None
    assert BatchFuzzyMatcher("a full phrase", "en").confidence("a full phrase") == 0.5
    assert BatchFuzzyMatcher("领地", "zh-CN").confidence("领土") is None
    assert BatchFuzzyMatcher("text", "en").confidence("...") is None
