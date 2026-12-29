"""Stable work budgets, independent of machine speed or SQLite plan wording."""
import sqlite3

import pytest

from scripts.core.archive_manager import ArchiveManager


@pytest.fixture
def archive(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.core.archive_manager.MODS_CACHE_DB_PATH", str(tmp_path / "a.db"))
    manager = ArchiveManager()
    db = manager.connection
    db.execute("INSERT INTO mods(mod_id, name) VALUES (1, 'test')")
    db.executemany("INSERT INTO source_versions(version_id, mod_id, snapshot_hash) VALUES (?,1,?)",
                   [(1, "old"), (2, "new")])
    db.executemany(
        "INSERT INTO source_entries(version_id, entry_key, source_text, file_path) VALUES (?,?,?,?)",
        [(2, f"k{i}", "text", "many.yml") for i in range(10000)] + [
            (1, "key", "old", "loc/x.yml"), (2, "key", "other", "other/x.yml"),
            (2, "key", "legacy", None), (2, "key", "basename", "x.yml"),
            (2, "key", "specific", "loc/x.yml"), (2, "old", "legacy only", None),
        ],
    )
    db.commit()
    try:
        yield manager
    finally:
        manager.close()


def test_lookup_budget_for_late_hit_and_miss(archive):
    db = archive.connection
    # Interrupt version-wide scans. An indexed lookup takes tens of VM instructions.
    cursor = db.cursor()
    db.set_progress_handler(lambda: 1, 2000)
    try:
        for key, expected in [("k9999", True), ("missing", False)]:
            row = archive._find_source_entry_id(cursor, 2, key, ["absolute/many.yml", "many.yml"])
            assert bool(row) is expected
    except sqlite3.OperationalError as exc:
        pytest.fail(f"Indexed lookup exceeded its work budget or failed: {exc}")
    finally:
        db.set_progress_handler(None, 0)


def test_lookup_preserves_version_and_prefers_specific_path_over_legacy(archive):
    cursor = archive.connection.cursor()
    def lookup(version, key, paths):
        row = archive._find_source_entry_id(cursor, version, key, paths)
        return cursor.execute("SELECT source_text FROM source_entries WHERE source_entry_id=?", (row[0],)).fetchone()[0]
    assert lookup(2, "key", ["absolute/loc/x.yml", "loc/x.yml", "x.yml"]) == "specific"
    assert lookup(1, "key", ["loc/x.yml"]) == "old"
    assert lookup(2, "old", ["new.yml"]) == "legacy only"
    assert lookup(2, "key", ["x.yml"]) == "basename"
    assert archive._find_source_entry_id(cursor, 1, "key", ["wrong.yml"]) is None


@pytest.fixture
def single_version_archive(tmp_path, monkeypatch):
    path = tmp_path / "single-version.sqlite"
    monkeypatch.setattr("scripts.core.archive_manager.MODS_CACHE_DB_PATH", str(path))
    manager = ArchiveManager()
    db = manager.connection
    db.execute("INSERT INTO mods(mod_id, name) VALUES (1, 'test')")
    db.execute("INSERT INTO mod_identities(mod_id, remote_file_id) VALUES (1, 'test-project')")
    db.execute("INSERT INTO source_versions(version_id, mod_id, snapshot_hash) VALUES (1, 1, 'only')")
    db.executemany(
        "INSERT INTO source_entries(source_entry_id, version_id, entry_key, source_text, file_path) "
        "VALUES (?,1,?,?,?)",
        [
            (1, "shared:", "relative source", "localization/test.yml"),
            (2, "z", "basename source", "test.yml"),
            (3, "shared", "legacy source", None),
            (4, "shared", "absolute source", "J:/mod/localization/test.yml"),
            (5, "shared", "unrelated source", "unrelated/test.yml"),
            (6, "a", "second relative source", "localization/test.yml"),
        ] + [(10 + i, f"k{i}", "text", "unrelated.yml") for i in range(10000)],
    )
    db.executemany(
        "INSERT INTO translated_entries(source_entry_id, language_code, translated_text, last_translated_at) "
        "VALUES (?,?,?,?)",
        [
            (3, "zh-CN", "legacy text", "2026-12-29"),
            (1, "zh-CN", "old relative text", None),
            (5, "zh-CN", "unrelated text", "2026-12-30"),
            (2, "zh-CN", "", "2026-12-28"),
            (1, "fr", "French text", "2026-12-30"),
        ] + [(10 + i, "zh-CN", "text", "2026-12-28") for i in range(10000)],
    )
    db.commit()
    try:
        yield manager, path
    finally:
        manager.close()


def test_single_version_file_read_budget_on_read_only_connection(single_version_archive):
    writer, db_path = single_version_archive
    writer.close()
    archive = ArchiveManager()
    archive._conn = sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)
    archive._conn.row_factory = sqlite3.Row
    archive._conn.set_progress_handler(lambda: 1, 2000)
    try:
        entries = archive.get_entries(
            project_id="test-project", mod_name="other", file_path=r"J:\mod\localization\test.yml"
        )
        assert [(row["key"], row["original"], row["translation"], row["file_path"]) for row in entries] == [
            ("shared", "relative source", "legacy text", "localization/test.yml"),
            ("z", "basename source", "", "test.yml"),
            ("shared", "legacy source", "legacy text", ""),
            ("shared", "absolute source", "legacy text", "J:/mod/localization/test.yml"),
            ("a", "second relative source", None, "localization/test.yml"),
        ]
        assert [row["translation"] for row in archive.get_entries(
            mod_name="test", file_path="J:/mod/localization/test.yml", language="fr"
        )] == ["French text", None, "French text", "French text", None]
        assert archive.get_entries(mod_name="test", file_path="unknown.yml", language="missing") == [
            {"key": "shared", "original": "legacy source", "translation": None, "file_path": ""}
        ]
    finally:
        archive.close()


def test_limited_file_read_still_searches_all_matching_translations(single_version_archive):
    archive, _ = single_version_archive
    options = {"mod_name": "test", "file_path": "J:/mod/localization/test.yml"}
    full = archive.get_entries(**options)
    # The translation for the first source row is stored against the third source row.
    assert archive.get_entries(**options, limit=1) == full[:1]
    assert archive.get_entries(**options, limit=0) == full
    assert archive.get_entries(**options, limit=-1) == full


def test_conflicting_equal_time_aliases_follow_historical_result(single_version_archive):
    archive, _ = single_version_archive
    archive.connection.execute(
        "UPDATE translated_entries SET last_translated_at='2026-12-29' "
        "WHERE source_entry_id=1 AND language_code='zh-CN'"
    )
    options = {"mod_name": "test", "file_path": "J:/mod/localization/test.yml"}
    fast = archive.get_entries(**options)
    legacy = archive.get_entries(**options, limit=-1)
    assert fast == legacy
    assert fast[0]["translation"] == fast[2]["translation"] == fast[3]["translation"]


def test_single_version_translation_update_avoids_aggregating_entries(single_version_archive):
    archive, _ = single_version_archive
    db = archive.connection
    db.set_progress_handler(lambda: 1, 2000)
    try:
        assert archive.update_translations(
            "test", "J:/mod/localization/test.yml", [{"key": "shared", "translation": "new absolute text"}],
            project_id="test-project",
        ) == 1
    finally:
        db.set_progress_handler(None, 0)
    assert db.execute(
        "SELECT translated_text FROM translated_entries WHERE source_entry_id=4 AND language_code='zh-CN'"
    ).fetchone()[0] == "new absolute text"


def test_multiple_versions_keep_language_specific_read_and_write_baselines(single_version_archive):
    archive, _ = single_version_archive
    db = archive.connection
    db.execute("UPDATE source_versions SET created_at = '2026-12-01' WHERE version_id = 1")
    db.execute(
        "INSERT INTO source_versions(version_id, mod_id, snapshot_hash, created_at) "
        "VALUES (2, 1, 'new', '2026-12-02')"
    )
    db.execute(
        "INSERT INTO source_entries(source_entry_id, version_id, entry_key, source_text, file_path) "
        "VALUES (7, 2, 'shared', 'new source', 'localization/test.yml')"
    )
    db.executemany(
        "INSERT INTO translated_entries(source_entry_id, language_code, translated_text, last_translated_at) "
        "VALUES (7, ?, ?, ?)",
        [("zh-CN", "older Chinese text", "2026-12-28"), ("fr", "newer French text", "2026-12-31")],
    )
    db.commit()

    options = {"project_id": "test-project", "file_path": "J:/mod/localization/test.yml"}
    assert archive.get_entries(**options, language="zh-CN")[0]["original"] == "relative source"
    assert archive.get_entries(**options, language="fr")[0]["original"] == "new source"
    assert archive.get_entries(**options, language=None)[0]["original"] == "new source"
    assert archive.get_entries(**options, language="missing")[0]["original"] == "new source"

    assert archive.update_translations(
        "test", entries=[{"key": "shared", "translation": "write to version one"}], **options
    ) == 1
    assert archive.update_translations(
        "test", entries=[{"key": "shared", "translation": "write to version two"}], language="fr", **options
    ) == 1
    translations = db.execute(
        "SELECT source_entry_id, translated_text FROM translated_entries "
        "WHERE translated_text LIKE 'write to version %' ORDER BY source_entry_id"
    ).fetchall()
    assert list(map(tuple, translations)) == [(4, "write to version one"), (7, "write to version two")]
