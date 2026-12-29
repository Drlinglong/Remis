import asyncio
import json
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from scripts.core import archive_manager
from scripts.core.project_manager import ProjectManager
from scripts.core.services import review_document
from scripts.core.services.project_manifest_scope import reuse_project_files
from scripts.core.services.proofreading_service import ProofreadingService
from scripts.routers import proofreading, translation_review
from scripts.web_server import app

REVIEW = "/api/agent/translation-review/scope"
PROOFREAD = "/api/proofread"
AGENT_PROOFREAD = "/api/agent/proofread"
KEY = "evt.1.t:0"


@pytest.fixture
def project(tmp_path, monkeypatch):
    source_root = tmp_path / "source"
    target_root = tmp_path / "translated"
    source = source_root / "localization/english/demo_l_english.yml"
    target = target_root / "localization/simp_chinese/demo_l_simp_chinese.yml"
    source.parent.mkdir(parents=True)
    target.parent.mkdir(parents=True)
    source.write_text(f'l_english:\n {KEY} "Original"\n', encoding="utf-8-sig")
    target.write_text(f'l_simp_chinese:\n {KEY} "草稿"\n', encoding="utf-8-sig")
    sidecar = source_root / ".remis_project.json"
    sidecar.write_text(json.dumps({"config": {"translation_dirs": [str(target_root)]}}), encoding="utf-8")
    target_id = str(uuid.uuid5(uuid.NAMESPACE_URL, target.as_posix().lower()))
    record = Mock()
    record.model_dump.side_effect = lambda: {
        "project_id": "scope", "name": "Demo", "source_path": str(source_root),
        "source_language": "en", "game_id": "victoria3",
    }
    repository = SimpleNamespace(
        get_project=AsyncMock(side_effect=lambda project_id: record if project_id == "scope" else None),
    )
    manager = ProjectManager(project_repository=repository)
    discover = Mock(wraps=manager.file_service.discover_files)
    monkeypatch.setattr(manager.file_service, "discover_files", discover)
    monkeypatch.setattr(translation_review.app_settings, "APP_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(archive_manager, "MODS_CACHE_DB_PATH", str(tmp_path / "archive.sqlite"))
    archive = archive_manager.ArchiveManager()
    try:
        mod = archive.get_or_create_mod_entry("Demo", "scope")
        keys = [{"key_part": KEY}]
        data = dict(filename=source.name, file_path=str(source), texts_to_translate=["Original"])
        version = archive.create_source_version(mod, [dict(data, key_map=dict(enumerate(keys)))])
        archive.archive_translated_results(
            version, {str(source): ["草稿"]}, [dict(data, key_map=keys)], "zh-CN",
        )
        service = ProofreadingService(manager, archive)
        monkeypatch.setattr(proofreading, "proofreading_service", service)
        monkeypatch.setattr(translation_review, "proofreading_service", service)
        yield SimpleNamespace(client=TestClient(app), discover=discover, target=target, target_id=target_id,
                              source=source, sidecar=sidecar, service=service)
    finally:
        archive.close()


@pytest.mark.parametrize("route", [PROOFREAD, AGENT_PROOFREAD])
def test_proofreading_reads_reuse_manifest_but_next_request_sees_removal(project, route):
    url = f"{route}/scope/{project.target_id}"
    response = project.client.get(url)
    assert response.status_code == 200, response.text
    assert "Original" in response.json()["file_content"]
    assert project.discover.call_count == 1

    project.target.unlink()
    response = project.client.get(url)
    assert response.status_code == 404, response.text
    assert response.json()["detail"]["code"] == "file_not_indexed"
    assert project.discover.call_count == 2


@pytest.mark.parametrize(("route", "scans"), [(PROOFREAD, 2), (AGENT_PROOFREAD, 3)])
def test_proofreading_save_shares_prewrite_lookup_and_reprojects_kanban(project, route, scans):
    data = project.client.get(f"{route}/scope/{project.target_id}").json()
    project.discover.reset_mock()
    response = project.client.post(f"{route}/save", json={
        "project_id": "scope", "file_id": project.target_id, "approved": True,
        "base_revision": data["document_revision"],
        "entries": [{"key": KEY, "translation": "修订"}],
    })
    assert response.status_code == 200, response.text
    assert "修订" in project.target.read_text(encoding="utf-8-sig")
    board = json.loads(project.sidecar.read_text(encoding="utf-8"))["kanban"]
    assert board["tasks"][project.target_id]["status"] == "done"
    assert project.discover.call_count == scans


@pytest.mark.asyncio
async def test_concurrent_direct_reads_discover_per_operation(project):
    service = project.service
    responses = await asyncio.gather(
        service.get_proofread_data("scope", project.target_id),
        service.get_proofread_data("scope", project.target_id),
    )
    assert all("Original" in response["file_content"] for response in responses)
    assert project.discover.call_count == 2


@pytest.mark.asyncio
async def test_explicit_refresh_and_child_task_use_live_files_inside_scope(project):
    service = project.service
    manager = service.project_manager

    @reuse_project_files
    async def interrupted_operation(service, project_id):
        files = await manager.get_project_files(project_id)
        assert project.target_id in {file["file_id"] for file in files}
        original = project.target.read_bytes()
        project.target.unlink()
        child_files = await asyncio.create_task(manager.get_project_files(project_id))
        assert project.target_id not in {file["file_id"] for file in child_files}
        fresh = await manager.refresh_project_files(project_id)
        assert project.target_id not in {file["file_id"] for file in fresh["files"]}
        assert await manager.get_project_files(project_id) == fresh["files"]
        project.target.write_bytes(original)
        raise RuntimeError("Interrupted operation.")

    with pytest.raises(RuntimeError, match="Interrupted operation"):
        await interrupted_operation(service, "scope")

    files = await manager.get_project_files("scope")
    assert project.target_id in {file["file_id"] for file in files}
    assert project.discover.call_count == 4


def _confirmed_review(project):
    url = f"{REVIEW}/{project.target_id}"
    response = project.client.get(url)
    assert response.is_success, response.text
    view = response.json()
    row = {key: view["entries"][0][key] for key in ("key", "occurrence", "fingerprint", "source", "target")}
    row["findings"] = [dict(category="translation", impact="medium", reason="Incorrect", replacement="定稿")]
    response = project.client.post(url + "/submit", json={
        "revision": view["revision"], "language": view["language"], "reviewer": "reviewer", "entries": [row],
    })
    assert response.is_success, response.text
    selection = {"plan_id": response.json()["plan_id"], "ids": [1]}
    response = project.client.post(url + "/context-preview", json=selection)
    assert response.is_success, response.text
    preview = response.json()
    response = project.client.post(url + "/context-confirm", json={
        **selection, "reviewer": "lead", "preview_id": preview["preview_id"],
        "entries": [{k: row[k] for k in ("key", "occurrence", "fingerprint")} for row in preview["entries"]],
    })
    assert response.is_success, response.text
    return url, {**selection, "approved": True}


def test_confirmed_review_apply_reuses_each_read_phase_manifest(project):
    url, payload = _confirmed_review(project)
    project.discover.reset_mock()

    response = project.client.post(url + "/apply", json=payload)

    assert response.status_code == 200, response.text
    assert response.json()["verified"]
    assert "定稿" in project.target.read_text(encoding="utf-8-sig")
    assert project.discover.call_count == 4


def test_review_save_rechecks_target_membership_before_writing(project, monkeypatch):
    url, payload = _confirmed_review(project)
    original = project.target.read_bytes()
    render = review_document._render

    def unregister_target(*args):
        output = render(*args)
        project.sidecar.write_text('{"config": {"translation_dirs": []}}', encoding="utf-8")
        return output

    monkeypatch.setattr(review_document, "_render", unregister_target)
    response = project.client.post(url + "/apply", json=payload)

    assert response.status_code == 409, response.text
    assert response.json()["detail"] == "file_not_indexed"
    assert project.target.read_bytes() == original


def _overview(project, *ids):
    response = project.client.post("/api/translation-review/scope/overview", json={"file_ids": list(ids)})
    assert response.status_code == 200, response.text
    return response.json()["files"]


def test_overview_reuses_only_unchanged_documents(project, monkeypatch):
    import os
    from scripts.core.services import review_overview

    second = project.target.with_name("next_l_simp_chinese.yml")
    second.write_bytes(project.target.read_bytes())
    project.source.with_name("next_l_english.yml").write_bytes(project.source.read_bytes())
    other_id = str(uuid.uuid5(uuid.NAMESPACE_URL, second.as_posix().lower()))
    spy = Mock(wraps=review_overview.build_plan)
    monkeypatch.setattr(review_overview, "build_plan", spy)
    ids = [project.target_id, other_id]
    first = _overview(project, *ids)
    assert project.discover.call_count == 1
    assert [item["file_id"] for item in first] == ids
    for item in first:
        assert not item["error"]
        assert item["view"] == project.client.get(f"{REVIEW}/{item['file_id']}?compact=true").json()
    assert _overview(project, *ids) == first
    assert spy.call_count == 2
    for path, old, new in [(project.target, "草稿", "修订"), (project.source, "Original", "Changed!")]:
        stat = path.stat()
        path.write_bytes(path.read_bytes().replace(old.encode(), new.encode()))
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        previous = spy.call_count
        next_views = _overview(project, *ids)
        assert next_views[0]["view"] != first[0]["view"]
        assert next_views[1] == first[1]
        assert spy.call_count == previous + 1
        first = next_views
    second.unlink()
    partial = _overview(project, *ids)
    assert partial[0] == first[0]
    assert partial[1]["error"] and partial[1]["view"] is None


def test_overview_tracks_receipts_archive_and_write_guards(project):
    original = _overview(project, project.target_id)[0]["view"]
    assert not original["findings"]
    url, payload = _confirmed_review(project)
    reviewed = _overview(project, project.target_id)[0]["view"]
    assert reviewed == project.client.get(url + "?compact=true").json()
    assert reviewed["context_review"] and reviewed["findings"][0]["eligible"]
    assert reviewed["plan_id"] == payload["plan_id"]
    archive = project.service.archive_manager
    archive.update_translations("Demo", str(project.source), [{"key": KEY, "translation": "外部"}],
                                "zh-CN", project_id="scope")
    updated = _overview(project, project.target_id)[0]["view"]
    assert updated == project.client.get(url + "?compact=true").json()
    assert not updated["findings"][0]["eligible"]
    before = project.target.read_bytes()
    assert project.client.post(url + "/apply", json=payload).status_code == 409
    assert project.target.read_bytes() == before


def test_overview_rechecks_after_successful_apply(project):
    url, payload = _confirmed_review(project)
    before = _overview(project, project.target_id)[0]["view"]
    assert before["context_review"]
    result = project.client.post(url + "/apply", json=payload)
    assert result.status_code == 200 and result.json()["verified"]
    after = _overview(project, project.target_id)[0]["view"]
    assert after == project.client.get(url + "?compact=true").json()
    assert after["plan_id"] != before["plan_id"]
    assert not after["context_review"]
    assert not any(item["eligible"] for item in after["findings"])


def test_overview_rejects_bad_selection_and_source_ids(project):
    url = "/api/translation-review/scope/overview"
    for ids in ([], ["x", "x"], [""], ["  "], [str(i) for i in range(257)]):
        assert project.client.post(url, json=dict(file_ids=ids)).status_code == 422
    source_id = str(uuid.uuid5(uuid.NAMESPACE_URL, project.source.as_posix().lower()))
    results = _overview(project, source_id, str(project.target), project.target_id)
    assert [r["view"] for r in results[:2]] == [None, None]
    assert results[2]["view"]["coverage"]["total"] == 1
    project.sidecar.write_text('{"config":{"translation_dirs":[]}}', encoding="utf-8")
    assert _overview(project, project.target_id)[0]["error"] == "file_not_indexed"


def test_overview_cache_is_bounded_and_never_shares_mutable_data():
    from scripts.core.services.review_overview import CompactPlans

    plans = CompactPlans(budget=24)
    plans.put("a", {"a": [1]})
    plans.get("a")["a"].append(2)
    assert plans.get("a") == {"a": [1]}
    plans.put("b", {"b": "1234567890"})
    assert plans.get("a") is None
    plans.put("c", {"c": "x" * 1000})
    assert plans.get("c") is None
    assert plans.size <= plans.budget
