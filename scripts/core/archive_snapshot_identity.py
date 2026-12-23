"""Canonical identity for archived source versions."""

import hashlib
import json

from .archive_result_persistence import source_entry_rows


def source_snapshot_hash(files, normalize_path):
    """Encode the source identities and recovery metadata without ambiguity."""
    paths = set()
    recovered = []
    for file in files:
        path = normalize_path(file.get("file_path") or file.get("filename", "unknown"))
        paths.add(path)
        recovered.extend(
            (path, entry.get("key_part"), entry.get("code"))
            for entry in file.get("recovered_entries", ())
        )

    entries = {}
    for _, key, text, path in source_entry_rows(None, files, normalize_path):
        entries.setdefault((path, key), []).append(text)
    # Entry order is immaterial except for duplicates, where the first row
    # wins in SQLite. Retain each duplicate group in its input order.
    rows = sorted((path, key, texts) for (path, key), texts in entries.items())
    payload = json.dumps(
        [sorted(paths), rows, sorted(recovered, key=lambda entry: tuple(str(value) for value in entry))],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "v2:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()
