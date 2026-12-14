import pytest

from scripts.core.services.translation_checkpoint_source import checkpoint_source_hash
from scripts.core.services.probably_stolen_batch_policy import checkpoint_policy
from scripts.core.services.source_snapshot_service import SourceFileInput, SourceSnapshotService


def test_native_csv_recovery_uses_worker_hash_and_detects_edits(tmp_path):
    source = tmp_path / "Localization" / "zh.csv"
    source.parent.mkdir()
    source.write_text('key,原文\n', encoding="utf-8")
    (tmp_path / "manifest.xml").write_text('<Manifest><ID>Test</ID></Manifest>', encoding="utf-8")
    recovery = {"source_root": str(tmp_path), "source_snapshot_hash": "legacy-yaml-hash",
                "configuration_snapshot": {"source_lang_code": "zh-CN", "batch_policy": checkpoint_policy()}}
    expected = SourceSnapshotService().build_snapshot([
        SourceFileInput(relative_path="Localization/zh.csv", path=str(source))]).source_snapshot_hash
    assert checkpoint_source_hash(recovery) == expected
    source.write_text('key,changed\n', encoding="utf-8")
    assert checkpoint_source_hash(recovery) != expected
    source.unlink()
    with pytest.raises(ValueError, match="native_locale_missing"):
        checkpoint_source_hash(recovery)


def test_other_game_retains_its_existing_identity(tmp_path):
    assert checkpoint_source_hash({"source_root": str(tmp_path), "source_snapshot_hash": "other-game"}) == "other-game"
