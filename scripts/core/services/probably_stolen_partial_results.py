"""Accept unambiguous, independently validated entries and persist partial batches."""
import json
from collections import Counter
from dataclasses import replace

from scripts.core.services import probably_stolen_batch_diagnostics as evidence
from scripts.core.services.probably_stolen_entry_contract import entry_ids, completeness_issues, load_response
from scripts.core.services.probably_stolen_terminology import violations
from scripts.core.translation_output_contract import TranslationContractError


def validate_entries(raw, task, record):
    from scripts.core.game_adapters.probably_stolen import ProbablyStolenAdapter
    data = load_response(raw)
    if not isinstance(data, dict) or set(data) != {"translations"} or not isinstance(data["translations"], list):
        raise TranslationContractError("Invalid translation envelope")
    rows = data["translations"]
    ids = entry_ids(task)
    counts = Counter(row.get("id") for row in rows if isinstance(row, dict) and isinstance(row.get("id"), str))
    mapped = {row["id"]: row["text"] for row in rows
              if isinstance(row, dict) and set(row) == {"id", "text"}
              and isinstance(row.get("id"), str) and row["id"] in ids
              and counts[row["id"]] == 1 and isinstance(row["text"], str)}
    values = []
    for key, source in zip(ids, task.texts):
        value = mapped.get(key)
        issues = ["missing_or_ambiguous_id"] if value is None else []
        if value is not None:
            issues += [issue.code for issue in ProbablyStolenAdapter().validate(source, value)]
            issues += completeness_issues(source, value, task.file_task.target_lang["code"])
            if violations(source, value, getattr(task, "terminology_constraints", [])):
                issues.append("terminology_review")
        if issues:
            record.setdefault("entry_issues", []).append({"id": key, "codes": issues})
        values.append(None if issues else value)
    record["accepted_count"] = sum(value is not None for value in values)
    record["failed_count"] = len(values) - record["accepted_count"]
    return values


def load(task, key):
    path = evidence.storage(task) / ("partial-" + key + ".json")
    if path.is_symlink():
        raise ValueError("Linked partial cache")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        values = data["translations"]
        if (data["source"] == task.texts and isinstance(values, list) and len(values) == len(task.texts)
                and all(value is None or isinstance(value, str) for value in values)):
            return values
    except (OSError, ValueError, KeyError, TypeError):
        pass
    from .probably_stolen_incremental_cache import previous_values
    return previous_values(task, key, "partial")


def save(task, key, values):
    import uuid
    root = evidence.storage(task)
    temporary = root / (uuid.uuid4().hex + ".tmp")
    with temporary.open("x", encoding="utf-8") as handle:
        json.dump({"source": task.texts, "translations": values}, handle, ensure_ascii=False)
    temporary.replace(root / ("partial-" + key + ".json"))


def retry_missing(handler, task, key, values, depth, translate):
    """Retry contiguous failed ranges; save each success before the next cancellation check."""
    cursor = 0
    while cursor < len(values):
        if values[cursor] is not None:
            cursor += 1
            continue
        end = cursor + 1
        while end < len(values) and values[end] is None:
            end += 1
        child = replace(task, texts=task.texts[cursor:end], start_index=task.start_index + cursor,
                        end_index=task.start_index + end)
        child.terminology_constraints = getattr(task, "terminology_constraints", [])
        child.retry_guidance = (
            "Previous validation failed. Preserve each source numeral in digit form, including repeated "
            "occurrences; do not spell numbers or multipliers out as words. Translate every sentence "
            "and retain all formatting tokens and required terminology. Keep separate source sentences "
            "separate, including sentence-ending punctuation after a short introduction. Do not turn "
            "a speaker's introduction into a vocative address."
        )
        result = translate(handler, child, depth + 1)
        task.warnings.extend(child.warnings)
        if result is not None:
            values[cursor:end] = result
            save(task, key, values)
        cursor = end
    return values if all(value is not None for value in values) else None
