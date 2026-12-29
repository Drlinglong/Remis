"""Exercise full-file GUI payloads against real temporary SQLite tables."""
from unittest.mock import AsyncMock

import pytest

from scripts.core.archive_manager import ArchiveManager
from scripts.core.services.proofreading_service import ProofreadingService, _file_revision


@pytest.mark.asyncio
async def test_editing_one_row_changes_only_one_archived_value(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.core.archive_manager.MODS_CACHE_DB_PATH", str(tmp_path / "db.sqlite"))
    source = tmp_path / "english" / "demo_l_english.yml"
    target = tmp_path / "simp_chinese" / "demo_l_simp_chinese.yml"
    keys = [f"test_{i}:0" for i in range(256)]
    for path, lang in [(source, "english"), (target, "simp_chinese")]:
        path.parent.mkdir()
        path.write_text(f"l_{lang}:\n" + "".join(f' {key} "{lang} {key}"\n' for key in keys),
                        encoding="utf-8-sig")
    pm = AsyncMock()
    pm.get_project.return_value = dict(name="Test", source_language="en", source_path=str(tmp_path))
    pm.get_project_files.return_value = [dict(file_id="target", file_path=str(target), file_type="translation")]
    archive = ArchiveManager()
    try:
        mod = archive.get_or_create_mod_entry("Test", "p")
        info = [dict(filename=source.name, file_path=str(source), texts_to_translate=["english " + k for k in keys],
                     key_map=[dict(key_part=k) for k in keys])]
        version = archive.create_source_version(mod, info)
        values = ["simp_chinese " + key for key in keys]
        archive.archive_translated_results(version, {str(source): values}, info, "zh-CN")
        db = archive.connection
        db.execute("UPDATE translated_entries SET last_translated_at = '2000-01-01'")
        db.commit()
        entries = [dict(key=k, translation=v) for k, v in zip(keys, values)]
        entries[-1]["translation"] = "Edited"
        before = db.total_changes
        service = ProofreadingService(pm, archive)
        result = await service.save_proofread_data("p", "target", entries, [], _file_revision(str(target)))
        assert result and result["status"] == "success"
        assert db.total_changes - before == 1
        assert db.execute("SELECT count(*) FROM translated_entries WHERE last_translated_at='2000-01-01'").fetchone()[0] == 255
        actual = archive.get_entries(project_id="p", file_path=str(source), language="zh-CN")
        assert {r["key"]: r["translation"] for r in actual} == {e["key"]: e["translation"] for e in entries}
        assert target.read_text(encoding="utf-8-sig").splitlines()[1:] == [
            f' {e["key"]} "{e["translation"]}"' for e in entries
        ]
    finally:
        archive.close()
