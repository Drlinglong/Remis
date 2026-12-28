"""Read current review archive evidence without initializing or migrating the database."""

import re
import sqlite3
from contextlib import closing
from pathlib import Path

from scripts.core import archive_manager as archive_module
from scripts.core.paradox_localization_parser import normalize_raw_value


def matches_review_baseline(archived: str, target: str) -> bool:
    """The game writer can serialize paired curly quotes as escaped ASCII quotes.

    Compare only this one-way transformation. The actual disk text remains the
    evidence for review, replacement and exact readback.
    """
    original = normalize_raw_value(archived)
    if original == target:
        return True
    return re.sub(r'“([^“”"]+)”', r'"\1"', original) == target


def read_review_archive(manager, project_id, source_path, language) -> list[dict]:
    if manager is None:
        return []
    query = {"project_id": project_id, "file_path": str(source_path), "language": language}
    with manager._operation_lock:
        if manager._conn is not None:
            return manager.get_entries(**query)
        path = Path(archive_module.MODS_CACHE_DB_PATH).resolve()
        if not path.is_file():
            return []
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as connection:
            connection.row_factory = sqlite3.Row
            reader = archive_module.ArchiveManager()
            reader._conn = connection
            return reader.get_entries(**query)
