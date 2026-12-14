"""Resolve explicit, completed project translations across managed job outputs."""
import json
from pathlib import Path

from scripts.core.game_adapters.probably_stolen import ProbablyStolenAdapter, LOCALES
from scripts.core.game_adapters.workflow_bridge import MANIFEST
from .agent_game_output_service import _path_has_reparse
from .probably_stolen_entry_contract import completeness_issues
from .probably_stolen_export import inspect_overlay


async def project_output_roots(project_id, file_ids, targets, project_manager, destination):
    if not file_ids or len(file_ids) > len(LOCALES) or len(set(file_ids)) != len(file_ids):
        raise ValueError("Select unique project translation file IDs")
    files = {row["file_id"]: row for row in await project_manager.get_project_files(project_id)}
    destination = Path(destination).resolve()
    roots, languages = [], []
    for file_id in file_ids:
        row = files.get(file_id)
        if (not row or row.get("project_id") != project_id
                or row.get("file_type") != "translation" or row.get("status") != "done"):
            raise ValueError("Select completed translation files registered to this project")
        path = Path(row["file_path"])
        if not path.is_absolute() or ".." in path.parts or not path.is_relative_to(destination):
            raise ValueError("Project translation is outside managed output storage")
        if _path_has_reparse(destination, path.relative_to(destination)) or not path.is_file():
            raise ValueError("Project translation must be an existing unlinked file")
        root = path.parent.parent
        preview = inspect_overlay(root)
        relative = path.relative_to(root).as_posix()
        if preview["files"] != [relative]:
            raise ValueError("Select exactly one language resource per project output")
        manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
        record = manifest["files"][relative]
        language = record.get("language")
        if language not in LOCALES or relative != f"Localization/{LOCALES[language]}.csv":
            raise ValueError("Project translation language does not match its resource path")
        sources = {entry["key"]: entry["source"] for entry in record["entries"]}
        for entry in ProbablyStolenAdapter().parse(path).entries:
            if completeness_issues(sources[entry.key], entry.value, language):
                raise ValueError("Resolve translation completeness issues before export")
        roots.append(root)
        languages.append(language)
    if len(set(languages)) != len(languages):
        raise ValueError("Select each project translation language only once")
    if targets is not None and (len(set(targets)) != len(targets) or set(targets) != set(languages)):
        raise ValueError("Requested languages must match the selected project translations")
    return roots
