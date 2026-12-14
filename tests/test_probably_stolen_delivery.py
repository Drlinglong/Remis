import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from scripts.core.services.probably_stolen_author_catalog import apply_author_catalog
from scripts.core.services.probably_stolen_multilingual import inspect_multilingual, export_multilingual
from scripts.routers.agent_probably_stolen_install import InstallPlan, inspect
from tests.test_probably_stolen import source, package
from scripts.core.game_adapters.workflow_bridge import build_snapshot, write_document


def test_combined_languages_install_safety(source, tmp_path):
    zh = package(source, tmp_path)
    snapshot = build_snapshot(str(source), {"id": "probably_stolen"}, {"code": "en"})
    document = snapshot[0]["key_map"][0]["adapter_document"]
    fr = tmp_path / "fr"
    write_document(document, "probably_stolen", ['Bonjour {0}! <b>Ouvrir</b>\\nSuite', 'Dire "oui"'], fr, {"code": "fr"})
    preview = inspect_multilingual([zh, fr])
    assert preview["language_count"] == 2
    agent = SimpleNamespace(DEST_DIR=str(tmp_path))
    result = export_multilingual([zh, fr], tmp_path / "probably-stolen-exports", preview["fingerprint"])
    game = tmp_path / "game"
    (game / "Mods").mkdir(parents=True)
    (game / "Probably Stolen.exe").write_bytes(b"fixture")
    request = InstallPlan(export_path=result["output_path"], mods_directory=str(game / "Mods"))
    planned = inspect(request, agent)
    assert len([p for p in planned["files"] if p.endswith('.csv')]) == 2
    Path(planned["destination"]).mkdir()
    with pytest.raises(ValueError, match="already exists"):
        inspect(request, agent)


def test_author_dictionary_sources_keep_original_comparison_and_deduplicate():
    entry = {"id": "one", "source": "English", "location": {"kind": "resource_json", "pointer": ["text", "中文"]}}
    assembly = {"file": "ProbablyStolenEnglishTranslationPatch.dll", "entries": [entry, {**entry, "id": "two"}],
                "methods": [{"type": "EnglishTranslationMod.TranslationCatalog", "name": name, "token": token}
                            for name, token in [("Load", 1), ("get_ShouldTranslate", 2)]]}
    scan = {"source_mod_id": "CyberElectronics", "assemblies": [assembly]}
    result = apply_author_catalog(scan, scan)
    entries = result["assemblies"][0]["entries"]
    assert entries[0]["source"] == "中文" and entries[0]["expected"] == "English"
    assert entries[0]["id"] == entries[1]["id"]
    assert entry["source"] == "English"


def test_prepared_checkpoint_hash_matches_worker_and_detects_source_changes(source):
    from scripts.core.services.translation_checkpoint_source import checkpoint_source_hash
    from scripts.workflows.initial_translate import _source_snapshot_hash
    (source / ".remis-managed-bindings.json").write_text("{}", encoding="utf-8")
    recovery = {"source_root": str(source), "source_snapshot_hash": "legacy-tree-hash",
                "configuration_snapshot": {"source_lang_code": "en"}}
    snapshot = build_snapshot(str(source), {"id": "probably_stolen"}, {"code": "en"})
    expected = _source_snapshot_hash(snapshot, str(source))
    assert checkpoint_source_hash(recovery) == expected
    path = Path(snapshot[0]["path"])
    path.write_text(path.read_text(encoding="utf-8").replace("Hello", "Welcome"), encoding="utf-8")
    assert checkpoint_source_hash(recovery) != expected
