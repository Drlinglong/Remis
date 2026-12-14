"""Explicit literal terminology constraints; no global synonym replacement."""
import json
import re


def constraints(terms, source_lang, target_lang):
    result = []
    for term in terms:
        if term.get("match_type") not in {"exact", "variant"}:
            continue
        metadata = term.get("metadata") or {}
        try:
            rules = json.loads(metadata.get("remarks") or "{}")
        except (ValueError, TypeError):
            continue
        if not isinstance(rules, dict):
            continue
        targets = rules.get("literal_targets", {}).get(target_lang)
        source = term.get("translations", {}).get(source_lang)
        if source and isinstance(targets, list) and targets and all(isinstance(t, str) and t for t in targets):
            result.append({"source": source, "targets": targets, "term_id": term.get("id")})
    return result


def contains(text, term):
    # CJK phrases have no whitespace boundary; Latin names must not match suffixes.
    if re.search(r"[\u4e00-\u9fff]", term):
        return term in text
    return bool(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text, re.IGNORECASE))


def violations(source, target, required):
    return [item for item in required if contains(source, item["source"])
            and not any(contains(target, value) for value in item["targets"])]
