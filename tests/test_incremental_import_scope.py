from pathlib import Path

import pytest

from scripts.core.services.incremental_import_scope import incremental_import_scope


def test_native_advance_preserves_binding_and_excludes_project_configuration(tmp_path):
    (tmp_path / "Localization").mkdir()
    (tmp_path / "Localization/zh.csv").write_text('key,"原文"\n', encoding="utf-8")
    for name in ["manifest.xml", ".remis-managed-bindings.json", ".remis_project.json", "original.dll"]:
        (tmp_path / name).write_text("fixture", encoding="utf-8")
    items = incremental_import_scope(tmp_path, {"id": "probably_stolen"}, lambda *args: [])
    assert {path.name for path in items} == {"Localization", "manifest.xml", ".remis-managed-bindings.json"}


def test_other_games_use_existing_import_scope(tmp_path):
    assert incremental_import_scope(tmp_path, {"id": "victoria3"}, lambda *args: ["legacy"]) == ["legacy"]


def test_native_scope_rejects_nested_link_before_any_copy(tmp_path):
    (tmp_path / "Localization").mkdir()
    (tmp_path / "outside.csv").write_text("outside", encoding="utf-8")
    try:
        (tmp_path / "Localization/link.csv").symlink_to(tmp_path / "outside.csv")
    except OSError:
        pytest.skip("Symlink creation unavailable")
    with pytest.raises((ValueError, OSError)):
        incremental_import_scope(tmp_path, {"id": "probably_stolen"}, lambda *args: [])
