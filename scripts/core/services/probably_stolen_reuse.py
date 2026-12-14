"""Explicitly selected, source-exact reviewed translations; never arbitrary output scans."""
import hashlib
import json
from pathlib import Path

from scripts.core.game_adapters.probably_stolen import ProbablyStolenAdapter
from scripts.core.game_adapters.workflow_bridge import atomic_write
from scripts.core.services.probably_stolen_entry_contract import completeness_issues

FILENAME = ".remis-reviewed-translations.json"


def eligible_rows(documents):
    candidates = {}
    for document in documents:
        for row in document["rows"]:
            source, target = row["source_value"], row["final_value"]
            if (not target.strip() or source == target or ProbablyStolenAdapter().validate(source, target)
                    or completeness_issues(source, target, document["target_language"])):
                continue
            if source in candidates and candidates[source] != target:
                raise ValueError("Conflicting reviewed translations for the same source")
            candidates[source] = target
    return candidates


def save_seed(root, language, documents):
    root = Path(root)
    from scripts.core.services.agent_game_output_service import _path_has_reparse
    if (_path_has_reparse(root.parent, Path(root.name))
            or ((root / FILENAME).exists() and _path_has_reparse(root, Path(FILENAME)))):
        raise ValueError("Linked reuse storage")
    candidates = eligible_rows(documents)
    path = root / FILENAME
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"languages": {}}
    data["languages"][language] = {"entries": candidates, "sources": [
        {"file_id": d["file_id"], "revision": d["document_revision"]} for d in documents]}
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2))
    return {"accepted_count": len(candidates), "language": language,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def load_matches(root, document, language):
    path = Path(root) / FILENAME
    if not path.exists():
        return {}
    from scripts.core.services.agent_game_output_service import _path_has_reparse
    if _path_has_reparse(Path(root), Path(FILENAME)):
        raise ValueError("Linked reuse storage")
    entries = json.loads(path.read_text(encoding="utf-8"))["languages"].get(language, {}).get("entries", {})
    return {i: entries[entry.value] for i, entry in enumerate(document.entries) if entry.value in entries}


def seed_fingerprint(root):
    """Bind resume configuration to the explicitly approved reuse material."""
    path = Path(root) / FILENAME
    if not path.exists():
        return None
    from scripts.core.services.agent_game_output_service import _path_has_reparse
    if _path_has_reparse(Path(root), Path(FILENAME)):
        raise ValueError("Linked reuse storage")
    return hashlib.sha256(path.read_bytes()).hexdigest()
