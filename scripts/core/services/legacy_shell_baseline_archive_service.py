"""Adopt an evidence-verified legacy custom archive as a separate shell baseline."""

import hashlib
import json

from scripts.core.archive_operation import archive_operation
from scripts.core.archive_shell_identity import _identity, _saved_identity, bind_shell_identity, shell_snapshot_hash
from scripts.core.services.source_snapshot_service import normalize_relative_path, normalize_source_key


@archive_operation
def plan_legacy_shell_baseline(manager, project_id, version_id, shell_config, source_entries, target_entries):
    """Inspect evidence and report counts without changing archive records."""
    connection = _connection(manager)
    with connection:
        connection.execute("BEGIN")
        plan, *_ = _prepare(
            manager, connection.cursor(), project_id, version_id, shell_config, source_entries, target_entries
        )
    return plan


@archive_operation
def apply_legacy_shell_baseline(
    manager, project_id, version_id, shell_config, source_entries, target_entries, expected_fingerprint
):
    """Recheck the approved evidence and atomically create the shell baseline."""
    connection = _connection(manager)
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.cursor()
        plan, mod_id, snapshot_hash, source, target = _prepare(
            manager, cursor, project_id, version_id, shell_config, source_entries, target_entries
        )
        if plan["fingerprint"] != expected_fingerprint:
            raise ValueError("Legacy shell baseline evidence changed after planning")
        if plan["status"] == "already_applied":
            return plan

        adopted_id = _insert_snapshot(cursor, mod_id, snapshot_hash, shell_config, source, target)
        latest = manager._get_latest_version_row(cursor, mod_id, language="custom", require_translations=True)
        if latest["version_id"] != adopted_id:
            raise ValueError("The new shell baseline would not be the latest custom archive")
        return {**plan, "status": "applied", "version_id": adopted_id}


def _connection(manager):
    connection = manager.connection
    if connection is None:
        raise ValueError("Translation archive database is unavailable")
    if connection.in_transaction:
        raise RuntimeError("Legacy shell baseline adoption requires its own archive transaction")
    return connection


def _entry_map(manager, rows):
    entries = {}
    for path, key, value in rows:
        try:
            if not isinstance(path, str):
                raise ValueError
            path = manager._normalize_archive_file_path(normalize_relative_path(path))
        except ValueError:
            raise ValueError("Baseline evidence contains an invalid localization path") from None
        key = normalize_source_key(key)
        if key is None or not isinstance(value, str):
            raise ValueError("Baseline evidence contains an invalid localization entry")
        identity = (path, key)
        if identity in entries:
            raise ValueError("Baseline evidence contains colliding localization entries")
        entries[identity] = value
    return entries


def _archive_maps(manager, cursor, version_id):
    rows = cursor.execute("""
        SELECT source.file_path, source.entry_key, source.source_text, translation.translated_text
        FROM source_entries AS source
        LEFT JOIN translated_entries AS translation
            ON translation.source_entry_id = source.source_entry_id AND translation.language_code = 'custom'
        WHERE source.version_id = ?
    """, (version_id,)).fetchall()
    source = _entry_map(manager, ((row[0], row[1], row[2]) for row in rows))
    target = _entry_map(manager, ((row[0], row[1], row[3]) for row in rows if row[3] is not None))
    return source, target


def _legacy_version(cursor, project_id, version_id):
    row = cursor.execute("""
        SELECT version.mod_id, version.snapshot_hash
        FROM source_versions AS version
        JOIN mod_identities AS identity ON identity.mod_id = version.mod_id
        WHERE identity.remote_file_id = ? AND version.version_id = ?
    """, (project_id, version_id)).fetchone()
    if row is None:
        raise ValueError("Legacy archive version does not belong to this project")
    if row["snapshot_hash"].startswith("shell-v1:") or _saved_identity(cursor, version_id) is not None:
        raise ValueError("Selected archive version is already a shell snapshot")
    return row


def _fingerprint(project_id, version_id, legacy_hash, shell_identity, source, archived_target, disk_target):
    payload = json.dumps(
        ["legacy-shell-baseline-v1", project_id, version_id, legacy_hash, shell_identity,
         sorted(source.items()), sorted(archived_target.items()), sorted(disk_target.items())],
        ensure_ascii=False, separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _prepare(manager, cursor, project_id, version_id, shell_config, source_entries, target_entries):
    identity = _identity(shell_config)
    if not identity[0] or not isinstance(identity[1], str) or not identity[1].strip():
        raise ValueError("Explicit shell-language name and key are required")
    legacy = _legacy_version(cursor, project_id, version_id)
    mod_id = legacy["mod_id"]
    source, archived_target = _archive_maps(manager, cursor, version_id)
    disk_source = _entry_map(manager, ((path, key, value) for (path, key), value in source_entries.items()))
    disk_target = _entry_map(manager, ((path, key, value) for (path, key), value in target_entries.items()))
    if not source or disk_source != source:
        raise ValueError("Source evidence must exactly match the legacy archive")
    if disk_target.keys() != archived_target.keys():
        raise ValueError("Target evidence must cover exactly the legacy custom translations")
    reusable_count = sum(bool(value.strip()) for value in disk_target.values())
    if not reusable_count:
        raise ValueError("Legacy shell baseline needs at least one reusable translation")

    fingerprint = _fingerprint(
        project_id, version_id, legacy["snapshot_hash"], identity, source, archived_target, disk_target
    )
    edits = sum(value != archived_target[key] for key, value in disk_target.items())
    plan = {
        "status": "ready",
        "project_id": project_id,
        "legacy_version_id": version_id,
        "fingerprint": fingerprint,
        "source_entry_count": len(source),
        "reusable_count": reusable_count,
        "disk_edits_count": edits,
        "archive_original_match_count": len(disk_target) - edits,
    }
    snapshot_hash = shell_snapshot_hash(fingerprint, shell_config)
    existing = cursor.execute(
        "SELECT version_id FROM source_versions WHERE mod_id = ? AND snapshot_hash = ?",
        (mod_id, snapshot_hash),
    ).fetchone()
    if existing:
        adopted_id = existing["version_id"]
        if _saved_identity(cursor, adopted_id) != identity or _archive_maps(manager, cursor, adopted_id) != (source, disk_target):
            raise ValueError("Existing adopted shell snapshot does not match the approved evidence")
        plan.update(status="already_applied", version_id=adopted_id)
    else:
        latest = manager._get_latest_version_row(cursor, mod_id, language="custom", require_translations=True)
        if latest is None or latest["version_id"] != version_id:
            raise ValueError("Selected version is not the latest custom archive")
    return plan, mod_id, snapshot_hash, source, disk_target


def _insert_snapshot(cursor, mod_id, snapshot_hash, shell_config, source, target):
    result = cursor.execute(
        "INSERT INTO source_versions (mod_id, snapshot_hash) VALUES (?, ?)", (mod_id, snapshot_hash)
    )
    version_id = result.lastrowid
    cursor.executemany("""
        INSERT INTO source_entries (version_id, file_path, entry_key, source_text) VALUES (?, ?, ?, ?)
    """, ((version_id, path, key, value) for (path, key), value in source.items()))
    bind_shell_identity(cursor, version_id, shell_config)
    ids = cursor.execute(
        "SELECT file_path, entry_key, source_entry_id FROM source_entries WHERE version_id = ?", (version_id,)
    ).fetchall()
    cursor.executemany("""
        INSERT INTO translated_entries (source_entry_id, language_code, translated_text)
        VALUES (?, 'custom', ?)
    """, ((entry_id, target[path, key]) for path, key, entry_id in ids if (path, key) in target))
    return version_id
