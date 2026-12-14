"""Static DLL inspection and governed text-only preparation/export contracts."""
import hashlib
import json
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from scripts.core.services import probably_stolen_preparation as preparation
from scripts.core.services.probably_stolen_managed_scan import classify, inspect_assembly, inspect_mod, candidate_id
from scripts.core.game_adapters.workflow_bridge import build_snapshot, write_document
from scripts.core.services.probably_stolen_export import inspect_overlay, export_overlay


@pytest.fixture
def scan(tmp_path, monkeypatch):
    original = tmp_path / "original"
    original.mkdir()
    (original / "manifest.xml").write_text('<Manifest><ID>fixture.original</ID></Manifest>', encoding="utf-8")
    (original / "Fixture.dll").write_bytes(b"fixture-hash-only-no-execution")
    storage = tmp_path / "storage"
    storage.mkdir()
    monkeypatch.setattr(preparation, "storage", lambda: storage)
    values = [("Visible name", "name", "recommended"), ("fixture.item", "id", "excluded")]
    entries = []
    for value, field, status in values:
        location = {"kind": "resource_json", "resource": "items.json", "pointer": ["0", field]}
        entries.append({"id": candidate_id("Fixture.dll", location, value), "source": value, "location": location,
                        "assembly": "Fixture.dll", "status": status, "reason": "fixture"})
    item = {"scan_id": "a" * 32, "source_path": str(original), "source_mod_id": "fixture.original",
        "manifest_sha256": hashlib.sha256((original / "manifest.xml").read_bytes()).hexdigest(),
        "entry_count": 2, "assemblies": [{"file": "Fixture.dll", "assembly_name": "Fixture",
            "mvid": "fixture-mvid", "sha256": hashlib.sha256((original / "Fixture.dll").read_bytes()).hexdigest(),
            "entries": entries, "resources": [], "methods": [], "resource_readers": [{"method_token": 0x06000001}],
            "static_roots": [{"field_token": 0x04000001, "field": "Cached"}]}]}
    (storage / (item["scan_id"] + ".json")).write_text(json.dumps(item), encoding="utf-8")
    return item


def test_classification_does_not_discard_single_word_ui_or_translate_ids():
    assert classify("Exit", il=True)[0] == "review"
    assert classify("Welcome", "en")[0] == "review"
    assert classify("Some value", "id")[0] == "excluded"
    assert classify("Item", "name")[0] == "recommended"


def test_actual_owned_binary_static_scan_and_non_clr_diagnostic(tmp_path):
    root = Path(__file__).resolve().parents[1]
    binary = root / "data/probably_stolen_companion/Remis.ProbablyStolen.Translation.dll"
    result = inspect_assembly(binary)
    assert result["assembly_name"] == "Remis.ProbablyStolen.Translation"
    assert result["entries"] and all(e["location"]["kind"] == "il_string" for e in result["entries"])
    assert not result["diagnostics"]
    (tmp_path / "manifest.xml").write_text('<Manifest><ID>broken</ID><Assemblies><Assembly>bad.dll</Assembly></Assemblies></Manifest>', encoding="utf-8")
    (tmp_path / "bad.dll").write_bytes(b"not a CLR image")
    assert inspect_mod(tmp_path)["diagnostics"][0]["code"] == "assembly_scan_failed"


def test_candidate_selection_roots_paging_and_hash_guard(scan):
    selected = [scan["assemblies"][0]["entries"][0]["id"]]
    binding = preparation.build_bindings(scan, selected, [{"assembly": "Fixture.dll", "field_token": 0x04000001}])
    assert binding["unselected_count"] == 1
    for keys, roots in [(selected * 2, []), (["unknown"], []),
                        ([scan["assemblies"][0]["entries"][1]["id"]], []),
                        (selected, [{"assembly": "Fixture.dll", "field_token": 123}]),
                        (selected, [{"assembly": "unknown.dll", "field_token": 123}])]:
        with pytest.raises(ValueError):
            preparation.build_bindings(scan, keys, roots)
    page = preparation.scan_summary(scan, status="recommended")
    assert page["filtered_count"] == 1 and "static_roots" not in page["assemblies"][0]
    assert preparation.scan_summary(scan, view="static_roots")["entries"][0]["field_token"] == 0x04000001
    scan["assemblies"][0]["entries"][0]["runtime_hook_supported"] = False
    with pytest.raises(ValueError, match="unsupported generic"):
        preparation.build_bindings(scan, selected, [])
    preparation.verify_scan(scan)
    (Path(scan["source_path"]) / "Fixture.dll").write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        preparation.verify_scan(scan)


@pytest.mark.asyncio
async def test_preparation_snapshot_export_provenance_and_no_source_dll(scan, tmp_path):
    selected = [scan["assemblies"][0]["entries"][0]["id"]]
    manager = type("Manager", (), {"create_project": AsyncMock(return_value={"project_id": "prepared"})})()
    result = await preparation.prepare_project(scan, preparation.build_bindings(scan, selected, []), "Text project", "en", manager)
    assert result["selected_entry_count"] == 1 and not result["runtime_verified"]
    prepared = Path(manager.create_project.call_args.kwargs["folder_path"])
    assert not list(prepared.glob("*.dll"))
    snapshot = build_snapshot(str(prepared), {"id": "probably_stolen"}, {"code": "en"})
    document = snapshot[0]["key_map"][0]["adapter_document"]
    output = tmp_path / "translated"
    write_document(document, "probably_stolen", ["可见名称"], output, {"code": "zh-CN"})
    preview = inspect_overlay(output)
    assert preview["managed_text"] and preview["runtime_capabilities"] == ["files", "reflection-external", "dynamic-code"]
    export = export_overlay(output, tmp_path / "exports", preview["fingerprint"])
    with zipfile.ZipFile(export["output_path"]) as archive:
        names = {Path(name).name for name in archive.namelist()}
        assert "Remis.ProbablyStolen.Managed.dll" in names and "Fixture.dll" not in names
        assert "remis-bindings.json" in names
        manifest = archive.read(export["mod_id"] + "/manifest.xml").decode("utf-8")
        assert "dynamic-code" in manifest and "fixture.original" in manifest
    (output / "remis-bindings.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="changed after source capture"):
        inspect_overlay(output)


def test_agent_prepare_approval_persistence_and_source_recheck(scan, tmp_path, monkeypatch):
    from scripts.routers import agent
    from scripts.core.agent_service import AgentRegistry
    from scripts.web_server import app
    registry = AgentRegistry(str(tmp_path / "registry.json"))
    monkeypatch.setattr(agent, "agent_registry", registry)
    create = AsyncMock(return_value={"project_id": "prepared"})
    monkeypatch.setattr(agent.project_manager, "create_project", create)
    client = TestClient(app)
    payload = {"scan_id": scan["scan_id"], "name": "prepared", "source_language": "en",
               "selected_entry_ids": [scan["assemblies"][0]["entries"][0]["id"]]}
    plan = client.post('/api/agent/probably-stolen/managed/prepare/plan', json=payload)
    assert plan.status_code == 200, plan.text
    body = {"plan_id": plan.json()["plan_id"]}
    assert client.post('/api/agent/probably-stolen/managed/prepare', json=body).status_code == 409
    create.assert_not_called()
    body["approved"] = True
    result = client.post('/api/agent/probably-stolen/managed/prepare', json=body)
    assert result.status_code == 200, result.text
    assert result.json()["project"]["project_id"] == "prepared"
    assert client.post('/api/agent/probably-stolen/managed/prepare', json=body).status_code == 409
    plan = client.post('/api/agent/probably-stolen/managed/prepare/plan', json=payload)
    (Path(scan["source_path"]) / "Fixture.dll").write_bytes(b"updated")
    body["plan_id"] = plan.json()["plan_id"]
    assert client.post('/api/agent/probably-stolen/managed/prepare', json=body).status_code == 409
    assert create.await_count == 1


def test_managed_binary_matches_own_sources():
    from scripts.core.services.probably_stolen_companion import runtime_payload
    binary, receipt = runtime_payload(True)
    assert binary.startswith(b"MZ")
    source = Path(__file__).resolve().parents[1] / "tools/probably_stolen_companion"
    for name, expected in receipt["source_sha256"].items():
        assert hashlib.sha256((source / name).read_bytes()).hexdigest() == expected
