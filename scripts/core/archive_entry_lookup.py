"""Read archived source rows and merge translations by the historical key."""

from sqlite3 import Cursor, Row
from typing import Any


_LOOKUP_PATH = """
    SELECT s.source_entry_id, s.entry_key, s.source_text, s.file_path,
           t.translated_text, t.last_translated_at
    FROM source_entries s
    LEFT JOIN translated_entries t
      ON t.source_entry_id = s.source_entry_id AND t.language_code = ?
    WHERE s.version_id = ? AND s.file_path IS ?
"""


def file_path_where_clause(candidates: list[str], column: str = "file_path") -> str:
    comparisons = [f"{column} = ?" for _ in candidates]
    comparisons.append(f"{column} IS NULL")
    return "(" + " OR ".join(comparisons) + ")"


def read_version_entries(
    cursor: Cursor,
    version_id: int,
    language: str | None,
    candidates: list[str],
    limit: int | None,
) -> list[dict[str, Any]]:
    if candidates and not limit:
        entries = _read_indexed_file(cursor, version_id, language, candidates)
        if entries is not None:
            return entries

    return _read_entries(cursor, version_id, language, candidates, limit)


def _read_indexed_file(
    cursor: Cursor, version_id: int, language: str | None, candidates: list[str]
) -> list[dict[str, Any]] | None:
    # Distinct path probes can use the existing (version_id, file_path, entry_key)
    # constraint, including pathless legacy rows. A path OR NULL can scan the version.
    paths = (*candidates, None)
    query = " UNION ALL ".join([_LOOKUP_PATH] * len(paths)) + " ORDER BY last_translated_at ASC"
    params = tuple(value for path in paths for value in (language, version_id, path))
    rows = cursor.execute(query, params).fetchall()

    keyed_rows = [(_normalized_key(row["entry_key"]), row) for row in rows]
    latest = {}
    for key, row in keyed_rows:
        translation = row["translated_text"]
        if translation is None:
            continue
        timestamp = row["last_translated_at"]
        if key in latest and latest[key][0] == timestamp and latest[key][1] != translation:
            # The historical ORDER BY has no tiebreaker. Reuse it for conflicting ties.
            return None
        latest[key] = (timestamp, translation)

    keyed_rows.sort(key=lambda item: item[1]["source_entry_id"])
    return [_entry(row, key, latest.get(key, (None, None))[1]) for key, row in keyed_rows]


def _read_entries(
    cursor: Cursor,
    version_id: int,
    language: str | None,
    candidates: list[str],
    limit: int | None,
) -> list[dict[str, Any]]:
    source_query = (
        "SELECT source_entry_id, entry_key, source_text, file_path "
        "FROM source_entries WHERE version_id = ?"
    )
    if candidates:
        source_query += f" AND {file_path_where_clause(candidates)}"
    if limit:
        source_query += f" LIMIT {int(limit)}"
    source_rows = cursor.execute(source_query, (version_id, *candidates)).fetchall()
    if not source_rows:
        return []

    translations_query = """
        SELECT s.entry_key, t.translated_text
        FROM translated_entries t
        JOIN source_entries s ON t.source_entry_id = s.source_entry_id
        WHERE s.version_id = ? AND t.language_code = ?
    """
    if candidates:
        translations_query += f" AND {file_path_where_clause(candidates, 's.file_path')}"
    # A limited source query still takes the newest translation across all path matches.
    translations_query += " ORDER BY t.last_translated_at ASC"
    translations = {
        _normalized_key(row["entry_key"]): row["translated_text"]
        for row in cursor.execute(translations_query, (version_id, language, *candidates))
    }
    results = []
    for row in source_rows:
        key = _normalized_key(row["entry_key"])
        results.append(_entry(row, key, translations.get(key)))
    return results


def _normalized_key(key: str) -> str:
    return key[:-1].strip() if key.endswith(":") else key


def _entry(row: Row, key: str, translation: str | None) -> dict[str, Any]:
    original = row["source_text"]
    return {
        "key": key,
        "original": original if original is not None else "",
        "translation": translation,
        "file_path": row["file_path"] or "",
    }
