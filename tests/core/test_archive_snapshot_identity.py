"""Regression coverage for versioned archive source identity."""

import hashlib

import pytest

from scripts.core.archive_manager import ArchiveManager
from scripts.core.batch_apply_archive import before_values, ensure_source_version, find_version, source_files


@pytest.fixture
def archive(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.core.archive_manager.MODS_CACHE_DB_PATH", str(tmp_path / "archive.sqlite"))
    manager = ArchiveManager()
    assert manager.initialize_database()
    yield manager
    manager.close()


def source_file(texts, keys=("first", "second"), path="localization/a.yml"):
    return {
        "filename": path,
        "file_path": path,
        "texts_to_translate": texts,
        "key_map": [{"key_part": key} for key in keys],
    }


@pytest.mark.parametrize("changed", [
    source_file(["a", "bc"]),
    source_file(["ab", "c"], keys=("renamed", "second")),
    source_file(["ab", "c"], path="localization/moved.yml"),
])
def test_source_identity_includes_paths_keys_and_entry_boundaries(archive, changed):
    mod = archive.resolve_mod_entry("Mod", "project")
    original = archive.create_source_version(mod, [source_file(["ab", "c"])])
    replacement = archive.create_source_version(mod, [changed])
    assert original and replacement and replacement != original
    assert archive.create_source_version(mod, [changed]) == replacement


def test_source_identity_canonicalizes_paths_and_unique_entry_order(archive):
    mod = archive.resolve_mod_entry("Mod", "project")
    one = source_file(["A", "B"])
    two = source_file(["X"], path="localization/b.yml")
    version = archive.create_source_version(mod, [one, two])
    reordered = source_file(["B", "A"], keys=("second", "first"), path=r"./localization\a.yml")
    assert version and archive.create_source_version(mod, [two, reordered]) == version


def test_source_identity_preserves_duplicate_winner(archive):
    mod = archive.resolve_mod_entry("Mod", "project")
    first = archive.create_source_version(mod, [source_file(["A", "B"], keys=("same", "same"))])
    second = archive.create_source_version(mod, [source_file(["B", "A"], keys=("same", "same"))])
    assert first and second and first != second
    row = archive.connection.execute(
        "SELECT source_text FROM source_entries WHERE version_id=?", (second,)
    ).fetchone()
    assert row["source_text"] == "B"


def test_source_identity_distinguishes_recovery_and_shell_configurations(archive):
    mod = archive.resolve_mod_entry("Mod", "project")
    file = source_file(["A", ""])
    file["archive_texts"] = ["A", ""]
    file["archive_key_map"] = file["key_map"]
    normal = archive.create_source_version(mod, [file])
    file["recovered_entries"] = [{"key_part": "second", "code": "missing_opening_quote"}]
    recovered = archive.create_source_version(mod, [file])
    shell = {"name": "Italian", "key": "l_english"}
    italian = archive.create_source_version(mod, [file], shell_config=shell)
    assert archive.create_source_version(mod, [file], shell_config=shell) == italian
    dutch = archive.create_source_version(mod, [file], shell_config={**shell, "name": "Dutch"})
    file["recovered_entries"][0]["code"] = "unterminated_quote"
    changed = archive.create_source_version(mod, [file], shell_config=shell)
    assert None not in {normal, recovered, italian, dutch, changed}
    assert len({normal, recovered, italian, dutch, changed}) == 5


def test_batch_reuses_only_matching_legacy_source_rows(archive):
    snapshot = {
        "project_id": "project",
        "project_name": "Mod",
        "files": [{
            "file_id": "file",
            "relative_path": "localization/a.yml",
            "entries": [{"id": "entry", "key": "first", "source": "A"}],
        }],
    }
    mod = archive.resolve_mod_entry("Mod", "project")
    files = source_files(snapshot)
    old = archive.create_source_version(mod, files)
    archive.archive_translated_results(old, {"localization/a.yml": ["old translation"]}, files, "zh-CN")
    archive.connection.execute(
        "UPDATE source_versions SET snapshot_hash=? WHERE version_id=?",
        (hashlib.sha256(b"A").hexdigest(), old),
    )
    archive.connection.commit()
    assert find_version(archive, snapshot) == old
    assert before_values(archive, snapshot, ["file"], "zh-CN") == {"entry": "old translation"}
    assert ensure_source_version(archive, snapshot) == old

    snapshot["files"].append({"file_id": "empty", "relative_path": "empty.yml", "entries": []})
    assert find_version(archive, snapshot) is None
    snapshot["files"].pop()

    snapshot["files"][0]["entries"][0]["key"] = "renamed"
    assert find_version(archive, snapshot) is None
    new = ensure_source_version(archive, snapshot)
    assert new and new != old
    assert find_version(archive, snapshot) == new
    assert archive.get_entries(project_id="project", language="zh-CN")[0]["translation"] == "old translation"
