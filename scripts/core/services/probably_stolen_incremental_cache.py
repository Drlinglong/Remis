"""Reuse exact-prompt accepted entries across fresh incremental output directories."""
import json
from pathlib import Path

from .agent_game_output_service import _path_has_reparse
from .probably_stolen_entry_contract import completeness_issues
from .probably_stolen_terminology import violations


def previous_values(task, key, prefix):
    from scripts.app_settings import DEST_DIR
    from scripts.core.game_adapters.probably_stolen import ProbablyStolenAdapter, LOCALES
    file = task.file_task
    language = file.target_lang["code"]
    if language not in LOCALES or file.output_folder_name != "IncrementalUpdate_" + language:
        return None
    base = Path(DEST_DIR).resolve()
    pattern = f"*/IncrementalUpdate_{language}/probably-stolen-batch-diagnostics/{prefix}-{key}.json"
    best = None
    for path in base.glob(pattern):
        if _path_has_reparse(base, path.relative_to(base)) or path.stat().st_size > 8 * 1024 * 1024:
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            values = payload["translations"]
            if (payload["source"] != task.texts or not isinstance(values, list)
                    or len(values) != len(task.texts)
                    or any(value is not None and not isinstance(value, str) for value in values)):
                continue
            if prefix == "accepted" and any(value is None for value in values):
                continue
            adapter = ProbablyStolenAdapter()
            if any(adapter.validate(source, value) or completeness_issues(source, value, language)
                   or violations(source, value, getattr(task, "terminology_constraints", []))
                   for source, value in zip(task.texts, values) if value is not None):
                continue
            if best is None or sum(value is not None for value in values) > sum(value is not None for value in best):
                best = values
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return best
