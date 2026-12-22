"""Exercise the real archive, GUI archive check and Agent preview without a provider."""
import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from scripts.core import archive_manager as archive_module
from scripts.core.paradox_localization_parser import parse_text
from scripts.core.project_manager import ProjectManager
from scripts.core.services import incremental_archive_service, initial_translation_snapshot_service as initial
from scripts.core.services.agent_baseline_association_service import associate_baseline
from scripts.core.services.agent_incremental_preview_service import build_incremental_preview


DEMO = Path(__file__).resolve().parents[1] / "source_mod" / "Test_Project_Remis_Vic3"
FROZEN = DEMO.with_name(DEMO.name + "_Incremental_Frozen")
PROJECT = {"name": "Vic3 Test", "project_id": "p1", "game_id": "victoria3", "source_language": "zh-CN"}


@pytest.fixture
def scenario(tmp_path, monkeypatch):
    monkeypatch.setattr(archive_module, "MODS_CACHE_DB_PATH", str(tmp_path / "archive.sqlite"))
    archive = archive_module.ArchiveManager()
    pm = SimpleNamespace(get_project=AsyncMock(return_value=PROJECT),
                         archive_service=SimpleNamespace(archive_manager=archive))
    monkeypatch.setattr(initial, "archive_manager", archive)
    monkeypatch.setattr(initial, "project_manager", pm)
    monkeypatch.setattr(incremental_archive_service, "archive_manager", archive)
    yield archive, pm
    archive.close()


def seed(archive, project_id):
    file = next(DEMO.rglob("remis_demo_l_simp_chinese.yml"))
    entries = parse_text(file.read_text(encoding="utf-8-sig")).entries
    files = [{"filename": file.name, "file_path": file.relative_to(DEMO).as_posix(),
              "texts_to_translate": [entry.value for entry in entries],
              "key_map": [{"key_part": entry.base_key + ":0"} for entry in entries]}]
    folder = "LocalFolder" if project_id else PROJECT["name"]
    mod, version = initial.create_source_snapshot(folder, files, 1, 2, project_id=project_id)
    archive.archive_translated_results(version, {file.name: [e.base_key for e in entries]}, files, "en")
    return mod


def preview(pm):
    return asyncio.run(build_incremental_preview("p1", FROZEN, ["en"], project_manager=pm))["summary"]


EXPECTED = dict(total=35, new=6, changed=2, unchanged=27, deleted=1, model_submitted=8, review_required=0)


def test_agent_immediately_after_initial_and_after_gui_check(scenario):
    archive, pm = scenario
    mod = seed(archive, "p1")
    assert preview(pm) == EXPECTED
    assert archive.get_mod_id_by_remote_id("p1") == mod
    assert asyncio.run(ProjectManager.check_project_archive(pm, "p1"))["exists"]
    assert preview(pm) == EXPECTED


def test_legacy_preview_cannot_silently_retranslate_or_attach(scenario):
    archive, pm = scenario
    mod = seed(archive, None)
    assert archive.get_mod_id_by_remote_id("local_Vic3 Test") == mod
    with pytest.raises(ValueError, match="baseline/associate"):
        preview(pm)
    service = incremental_archive_service.IncrementalArchiveService(archive)
    with pytest.raises(ValueError, match="baseline/associate"):
        service.get_language_entries_and_baseline(project_id="p1", project_name=PROJECT["name"], language_code="en")
    assert archive.get_mod_id_by_remote_id("p1") is None
    assert asyncio.run(ProjectManager.check_project_archive(pm, "p1"))["exists"]
    entries, _ = service.get_language_entries_and_baseline(
        project_id="p1", project_name=PROJECT["name"], language_code="en"
    )
    assert len(entries) == 30
    assert preview(pm) == EXPECTED


def test_foreign_project_cannot_be_adopted_by_name(scenario):
    archive, pm = scenario
    foreign = seed(archive, "other")
    with pytest.raises(ValueError, match="another project"):
        preview(pm)
    with pytest.raises(ValueError, match="baseline_identity_conflict"):
        asyncio.run(associate_baseline("p1", PROJECT, pm))
    assert not asyncio.run(ProjectManager.check_project_archive(pm, "p1"))["exists"]
    assert archive.get_latest_version(mod_name="Vic3", project_id="p1") is None
    assert archive.get_mod_id_by_remote_id("p1") is None
    own = seed(archive, "p1")
    assert own != foreign
    assert archive.get_mod_id_by_remote_id("other") == foreign
    assert preview(pm) == EXPECTED


def test_no_previous_archive_still_allows_new_entries(scenario):
    _, pm = scenario
    assert preview(pm)["new"] == 35


def test_legacy_api_preview_and_plan_require_association(scenario, monkeypatch):
    from fastapi.testclient import TestClient
    from scripts.core.services import agent_incremental_plan_service
    from scripts.routers import agent_incremental
    from scripts.web_server import app

    archive, pm = scenario
    seed(archive, None)
    monkeypatch.setattr(agent_incremental, "project_manager", pm)
    monkeypatch.setattr(agent_incremental_plan_service, "project_manager", pm)
    client = TestClient(app)
    body = {"custom_source_path": str(FROZEN.resolve()), "target_lang_codes": ["en"]}
    route = "/api/agent/projects/p1/incremental-preview"
    for response in (
        client.post(route, json=body),
        client.post("/api/agent/jobs/plan", json=dict(body, project_id="p1", workflow="incremental",
                                                     api_provider="openai", dry_run=False)),
    ):
        assert response.status_code == 400, response.text
        assert "baseline/associate" in response.json()["detail"]["message"]
    assert archive.get_mod_id_by_remote_id("p1") is None
    pm.check_project_archive = lambda pid: ProjectManager.check_project_archive(pm, pid)
    assert asyncio.run(associate_baseline("p1", PROJECT, pm))["exists"]
    assert client.post(route, json=body).json()["summary"] == EXPECTED
