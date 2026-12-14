from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from scripts.core.game_adapters.workflow_bridge import build_snapshot, write_document
from scripts.core.services.probably_stolen_export_selection import project_output_roots
from tests.test_probably_stolen import source


def outputs(source, tmp_path):
    snapshot = build_snapshot(str(source), {"id": "probably_stolen"}, {"code": "en"})
    document = snapshot[0]["key_map"][0]["adapter_document"]
    records = []
    for language in ["fr", "de"]:
        root = tmp_path / ("job-" + language) / language
        write_document(document, "probably_stolen", ['Bonjour {0}! <b>Ouvrir</b>\\nSuite', 'Dire "oui"'], root, {"code": language})
        records.append({"file_id": language, "project_id": "project", "status": "done",
                        "file_type": "translation", "file_path": str(root / "Localization" / (language + ".csv"))})
    return records


@pytest.mark.asyncio
async def test_cross_job_selection_is_explicit_and_project_owned(source, tmp_path):
    records = outputs(source, tmp_path)
    manager = SimpleNamespace(get_project_files=AsyncMock(return_value=records))
    roots = await project_output_roots("project", ["de", "fr"], ["fr", "de"], manager, tmp_path)
    assert [root.name for root in roots] == ["de", "fr"]
    for ids, targets in [(["foreign"], None), (["de", "de"], None), (["fr"], ["de"])]:
        with pytest.raises(ValueError):
            await project_output_roots("project", ids, targets, manager, tmp_path)


@pytest.mark.asyncio
@pytest.mark.parametrize("change", [{"status": "todo"}, {"file_type": "source"}, {"project_id": "foreign"}])
async def test_unfinished_or_foreign_registration_is_rejected(source, tmp_path, change):
    record = {**outputs(source, tmp_path)[0], **change}
    manager = SimpleNamespace(get_project_files=AsyncMock(return_value=[record]))
    with pytest.raises(ValueError, match="registered"):
        await project_output_roots("project", ["fr"], None, manager, tmp_path)


@pytest.mark.asyncio
async def test_outside_storage_and_token_damage_are_rejected(source, tmp_path):
    records = outputs(source, tmp_path)
    manager = SimpleNamespace(get_project_files=AsyncMock(return_value=records))
    with pytest.raises(ValueError, match="outside"):
        await project_output_roots("project", ["fr"], None, manager, tmp_path / "other-storage")
    path = Path(records[0]["file_path"])
    path.write_text(path.read_text(encoding="utf-8").replace("{0}", ""), encoding="utf-8")
    with pytest.raises(ValueError, match="token"):
        await project_output_roots("project", ["fr"], None, manager, tmp_path)


def test_api_cross_job_export_revalidates_registration_and_fingerprint(source, tmp_path, monkeypatch):
    from scripts.routers import agent
    from scripts.core.agent_service import AgentRegistry
    from scripts.web_server import app
    records = outputs(source, tmp_path)
    registry = AgentRegistry(str(tmp_path / "registry.json"))
    monkeypatch.setattr(agent, "agent_registry", registry)
    monkeypatch.setattr(agent, "DEST_DIR", str(tmp_path))
    monkeypatch.setattr(agent.project_manager, "get_project", AsyncMock(return_value={"game_id": "probably_stolen"}))
    monkeypatch.setattr(agent.project_manager, "get_project_files", AsyncMock(side_effect=lambda _: list(records)))
    monkeypatch.setattr(agent.task_state, "get_task", lambda _: {"status": "completed"})
    monkeypatch.setattr(agent.task_state, "get_repository", lambda: None)
    registry.record_job(job_id="anchor", project_id="project", plan_id="fixture", kind="translation", execution_args={})
    client = TestClient(app)
    body = {"job_id": "anchor", "translation_file_ids": ["fr", "de"], "target_languages": ["fr", "de"]}
    preview = client.post('/api/agent/probably-stolen/export/plan', json=body)
    assert preview.status_code == 200, preview.text
    plan_id = preview.json()["plan_id"]
    assert client.post('/api/agent/probably-stolen/export', json={"plan_id": plan_id}).status_code == 409
    missing = records.pop()
    assert client.post('/api/agent/probably-stolen/export', json={"plan_id": plan_id, "approved": True}).status_code == 409
    assert not (tmp_path / "probably-stolen-exports").exists()
    records.append(missing)
    path = Path(records[0]["file_path"])
    before = path.read_bytes()
    path.write_text(path.read_text(encoding="utf-8").replace("Bonjour", "Salut"), encoding="utf-8")
    assert client.post('/api/agent/probably-stolen/export', json={"plan_id": plan_id, "approved": True}).status_code == 409
    path.write_bytes(before)
    result = client.post('/api/agent/probably-stolen/export', json={"plan_id": plan_id, "approved": True})
    assert result.status_code == 200, result.text
    assert result.json()["language_count"] == 2
    assert result.json()["requires_original_mod"] is True
    assert result.json()["deployed"] is False
