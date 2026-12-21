import sqlite3

import pytest

import scripts.core.archive_manager as archive_manager_module
from scripts.core.archive_manager import ArchiveManager
from scripts.core.archive_shell_identity import bind_shell_identity, verified_shell_entries
from scripts.core.services.legacy_shell_baseline_archive_service import (
    apply_legacy_shell_baseline,
    plan_legacy_shell_baseline,
)


PROJECT = "project-42"
SHELL = {"name": "Italian", "key": "l_english"}
PATH = "localization/english/events_l_english.yml"
SECOND_PATH = "localization/english/other_l_english.yml"
SOURCES = {(PATH, "one"): "A $token$.", (PATH, "two"): "B", (SECOND_PATH, "one"): ""}
DISK = {(PATH, "one"): "A aggiornato $token$.", (PATH, "two"): "Beta"}


@pytest.fixture
def legacy_archive(tmp_path, monkeypatch):
    monkeypatch.setattr(archive_manager_module, "MODS_CACHE_DB_PATH", str(tmp_path / "archive.sqlite"))
    manager = ArchiveManager()
    mod_id = manager.resolve_mod_entry("Example", PROJECT)
    version_id = _new_version(manager, mod_id, "legacy", SOURCES, {(PATH, "one"): "Alfa $token$.", (PATH, "two"): "Beta"})
    yield manager, mod_id, version_id
    manager.close()


def _new_version(manager, mod_id, snapshot, source, target, *, shell=None):
    connection = manager.connection
    with connection:
        cursor = connection.cursor()
        version = cursor.execute(
            "INSERT INTO source_versions (mod_id, snapshot_hash) VALUES (?, ?)", (mod_id, snapshot)
        ).lastrowid
        if shell is not None:
            bind_shell_identity(cursor, version, shell)
        for (path, key), value in source.items():
            entry = cursor.execute("""
                INSERT INTO source_entries (version_id, file_path, entry_key, source_text)
                VALUES (?, ?, ?, ?)
            """, (version, path, key, value)).lastrowid
            if (path, key) in target:
                cursor.execute("""
                    INSERT INTO translated_entries (source_entry_id, language_code, translated_text)
                    VALUES (?, 'custom', ?)
                """, (entry, target[path, key]))
    return version


def _archive_counts(manager):
    return tuple(manager.connection.execute("""
        SELECT (SELECT COUNT(*) FROM source_versions), (SELECT COUNT(*) FROM source_entries),
            (SELECT COUNT(*) FROM archive_shell_identities), (SELECT COUNT(*) FROM translated_entries)
    """).fetchone())


def _custom_values(manager, version):
    return {tuple(row) for row in manager.connection.execute("""
        SELECT source.file_path, source.entry_key, target.translated_text
        FROM source_entries AS source
        JOIN translated_entries AS target ON target.source_entry_id = source.source_entry_id
        WHERE source.version_id = ? AND target.language_code = 'custom'
    """, (version,))}


def test_exact_adoption_and_retry_preserve_original_archive(legacy_archive):
    manager, _, version = legacy_archive
    original_counts = _archive_counts(manager)
    plan = plan_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, DISK)
    assert plan["source_entry_count"] == 3
    assert plan["reusable_count"] == 2
    assert plan["disk_edits_count"] == 1
    assert plan["archive_original_match_count"] == 1
    assert _archive_counts(manager) == original_counts

    adopted = apply_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, DISK, plan["fingerprint"])
    assert adopted["status"] == "applied"
    assert adopted["version_id"] != version
    assert manager.get_latest_version(project_id=PROJECT, language="custom")["id"] == adopted["version_id"]
    archived = verified_shell_entries(manager, PROJECT, SHELL)
    assert {(row["file_path"], row["key"]): row["translation"] for row in archived if row["translation"]} == DISK
    assert _custom_values(manager, version) == {(PATH, "one", "Alfa $token$."), (PATH, "two", "Beta")}
    assert _archive_counts(manager) == (2, 6, 1, 4)
    assert all(value not in str(adopted) for value in DISK.values())

    reordered = dict(reversed(list(DISK.items())))
    retry = apply_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, reordered, plan["fingerprint"])
    assert retry == {**adopted, "status": "already_applied"}
    assert _archive_counts(manager) == (2, 6, 1, 4)


@pytest.mark.parametrize("case", ["source-change", "target-missing", "target-extra", "collision", "foreign"])
def test_evidence_and_project_must_match(legacy_archive, case):
    manager, _, version = legacy_archive
    source, target, project = SOURCES.copy(), DISK.copy(), PROJECT
    if case == "source-change":
        source[PATH, "one"] += " changed"
    if case == "target-missing":
        target.pop((PATH, "two"))
    if case == "target-extra":
        target[SECOND_PATH, "one"] = ""
    if case == "collision":
        source["./" + PATH, "one:"] = source[PATH, "one"]
    if case == "foreign":
        manager.resolve_mod_entry("Foreign Archive", "foreign-project")
        project = "foreign-project"
    with pytest.raises(ValueError):
        plan_legacy_shell_baseline(manager, project, version, SHELL, source, target)
    assert _archive_counts(manager) == (1, 3, 0, 2)


def test_stale_approval_and_transaction_failure_leave_no_snapshot(legacy_archive):
    manager, _, version = legacy_archive
    plan = plan_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, DISK)
    edited = {**DISK, (PATH, "two"): "Modificato"}
    with pytest.raises(ValueError, match="changed after planning"):
        apply_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, edited, plan["fingerprint"])
    assert _archive_counts(manager) == (1, 3, 0, 2)

    manager.connection.execute("""
        CREATE TRIGGER fail_adoption BEFORE INSERT ON translated_entries
        WHEN NEW.translated_text = 'Beta'
        BEGIN SELECT RAISE(ABORT, 'test rollback'); END
    """)
    with pytest.raises(sqlite3.IntegrityError, match="test rollback"):
        apply_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, DISK, plan["fingerprint"])
    assert _archive_counts(manager) == (1, 3, 0, 2)


def test_latest_custom_required_but_exact_replay_does_not_reactivate(legacy_archive):
    manager, mod_id, version = legacy_archive
    plan = plan_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, DISK)
    adopted = apply_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, DISK, plan["fingerprint"])
    french = {"name": "French", "key": "l_french"}
    newer = _new_version(manager, mod_id, "shell-v1:newer", SOURCES, DISK, shell=french)

    assert manager.get_latest_version(project_id=PROJECT, language="custom")["id"] == newer
    with pytest.raises(ValueError, match="not the latest custom"):
        plan_legacy_shell_baseline(manager, PROJECT, version, french, SOURCES, DISK)
    with pytest.raises(ValueError, match="already a shell snapshot"):
        plan_legacy_shell_baseline(manager, PROJECT, newer, french, SOURCES, DISK)

    replay = apply_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, DISK, plan["fingerprint"])
    assert replay == {**adopted, "status": "already_applied"}
    assert manager.get_latest_version(project_id=PROJECT, language="custom")["id"] == newer


def test_existing_snapshot_must_match_recorded_evidence_for_retry(legacy_archive):
    manager, _, version = legacy_archive
    plan = plan_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, DISK)
    adopted = apply_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, DISK, plan["fingerprint"])
    with manager.connection:
        manager.connection.execute("""
            UPDATE translated_entries SET translated_text = 'Changed after adoption'
            WHERE language_code = 'custom' AND source_entry_id IN (
                SELECT source_entry_id FROM source_entries WHERE version_id = ?
            )
        """, (adopted["version_id"],))
    with pytest.raises(ValueError, match="does not match the approved evidence"):
        apply_legacy_shell_baseline(manager, PROJECT, version, SHELL, SOURCES, DISK, plan["fingerprint"])
    assert _archive_counts(manager) == (2, 6, 1, 4)
