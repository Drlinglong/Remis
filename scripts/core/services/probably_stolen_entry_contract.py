"""ID alignment and conservative completeness screening for Probably Stolen."""
import json
import re
from collections import Counter

from scripts.core.translation_output_contract import TranslationContractError


def entry_ids(task):
    """Use request-local IDs and restore file order before returning translations."""
    return [str(index) for index in range(1, len(task.texts) + 1)]


def active_ids():
    from scripts.core.services.probably_stolen_batch_diagnostics import ATTEMPT
    return (ATTEMPT.get() or {}).get("entry_ids")


def schema(ids, count_bounds=True):
    items = {"type": "array", "items": {"type": "object", "properties": {
        "id": {"type": "string", "enum": ids}, "text": {"type": "string"}},
        "required": ["id", "text"], "additionalProperties": False}}
    if count_bounds:
        items.update(minItems=len(ids), maxItems=len(ids))
    return {"type": "object", "properties": {"translations": items},
            "required": ["translations"], "additionalProperties": False}


def _unique_object(pairs):
    # Reject ambiguous objects before a duplicate ID or text field can win silently.
    result = dict(pairs)
    if len(result) != len(pairs):
        raise TranslationContractError("Duplicate field in structured translation response")
    return result


def load_response(raw):
    return json.loads(raw, object_pairs_hook=_unique_object)


def validate_response(raw, ids):
    try:
        data = load_response(raw)
        if not isinstance(data, dict) or set(data) != {"translations"}:
            raise ValueError("envelope")
        rows = data["translations"]
        if not isinstance(rows, list) or len(rows) != len(ids):
            raise ValueError("count")
        mapped = {}
        for row in rows:
            if (not isinstance(row, dict) or set(row) != {"id", "text"}
                    or not isinstance(row["id"], str) or row["id"] not in ids
                    or row["id"] in mapped or not isinstance(row["text"], str)):
                raise ValueError("identity")
            mapped[row["id"]] = row["text"]
        if set(mapped) != set(ids):
            raise ValueError("missing identity")
        return [mapped[key] for key in ids]
    except (ValueError, TypeError, KeyError) as error:
        raise TranslationContractError("Invalid Probably Stolen entry IDs or output structure") from error


def completeness_issues(source, target, language):
    """Screening flags block acceptance, not proof of a mistranslation."""
    clean = lambda text: re.sub(r"<[^>]+>|\{[^}]+\}|\\n", " ", text)
    source, target = clean(source), clean(target)
    issues = []
    if source.strip() and not target.strip():
        issues.append("empty_translation")
    if language not in {"zh-CN", "ja"} and re.search(r"[\u4e00-\u9fff]", target):
        issues.append("source_script_remaining")
    numbers = lambda text: Counter(re.findall(r"\d+(?:[.,]\d+)*", text))
    if numbers(source) - numbers(target):
        issues.append("number_missing_or_changed")
    cjk = len(re.findall(r"[\u4e00-\u9fff]", source))
    if language not in {"zh-CN", "ja"} and cjk >= 25 and len(target.strip()) < cjk * 1.25:
        issues.append("suspicious_short_translation")
    if len(re.findall(r"[。！？]", source)) >= 2 and len(re.findall(r"[.!?。！？]", target)) < 2:
        issues.append("possible_sentence_omission")
    return issues
