from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from scripts.routers import translation_review as api
from scripts.web_server import app

BASE = "/api/agent/translation-review/p/f"
GUI = BASE.replace("/agent", "")


@pytest.fixture
def review(tmp_path, monkeypatch):
    rows = [dict(key=f"name{i}", source=f"Name {i}", target=f"名称{i}", occurrence=1,
                 line_number=i + 2, protected=False) for i in range(18)]
    rows[2].update(source="Use $name0$", target="使用$name0$")
    doc = dict(rows=rows, revision="rev", language="zh", write_blocked=None)
    monkeypatch.setattr(api.app_settings, "APP_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(api, "load_document", AsyncMock(return_value=doc))
    save = AsyncMock(return_value=True)
    monkeypatch.setattr(api, "save_document", save)
    return TestClient(app), doc, save


def finding(replacement="名称", category="translation"):
    return dict(category=category, impact="medium", reason="incorrect", replacement=replacement)


def report(client, count=18):
    result = client.get(BASE)
    assert result.status_code == 200, result.text
    data = result.json()
    entries = [{k: row[k] for k in ("key", "occurrence", "source", "target", "fingerprint")}
               for row in data["entries"][:count]]
    for entry in entries:
        entry["findings"] = []
    return dict(revision=data["revision"], reviewer="A", entries=entries, language=data["language"])


def test_receipts_are_bound_to_evidence_and_reused_selectively(review):
    client, doc, save = review
    compact = client.get(GUI + "?compact=true").json()
    assert "entries" not in compact and compact["plan_id"] == client.get(BASE).json()["plan_id"]
    body = report(client, 16)
    for entry in body["entries"][:2]:
        entry["findings"] = [finding()]
    for field, wrong in (("source", "bad"), ("occurrence", 2), ("fingerprint", "old")):
        invalid = dict(body, entries=[body["entries"][0], dict(body["entries"][1], **{field: wrong})])
        checks = client.post(BASE + "/preview", json=invalid).json()["checks"]
        assert not checks[0]["error"] and checks[1]["error"]
        assert client.post(BASE + "/submit", json=invalid).status_code == 409
    for invalid in (dict(body, language="de"), dict(body, revision="old"),
                    dict(body, entries=body["entries"] * 2)):
        assert client.post(BASE + "/submit", json=invalid).status_code == 409
    assert client.get(BASE).json()["coverage"]["reviewed"] == 0
    for reviewer in ("A", "B", "A"):
        data = client.post(BASE + "/submit", json=dict(body, reviewer=reviewer)).json()
        assert data["coverage"] == dict(total=18, reviewed=16, flagged=2, clean=14,
                                        unreviewed=2, remaining=2, stale=0, removed=0, unpaired=0)
        assert len(data["findings"]) == 2
    assert client.get(BASE + "2").json()["coverage"]["reviewed"] == 0
    client.post(BASE + "/submit", json=report(client))
    doc["rows"][0]["target"] += "!"
    doc["rows"][1]["source"] += "!"
    doc["revision"] = "next"
    data = client.get(BASE).json()
    assert data["coverage"]["reviewed"] == 15
    assert [e["reason"] for e in data["entries"][:3]] == ["target", "source", "context"]
    doc["rows"].pop()
    assert client.get(BASE).json()["coverage"]["removed"] == 1
    save.assert_not_called()


def test_bulk_needs_exact_current_safe_selection(review):
    client, doc, save = review
    doc["rows"][3]["protected"] = True
    body = report(client)
    for entry, proposal in zip(body["entries"], [finding(), finding(), finding("丢变量"),
                                                finding(), finding(None), finding("x", "style")]):
        entry["findings"] = [proposal]
    view = client.post(BASE + "/submit", json=body).json()
    assert [i["blocked_reason"] for i in view["findings"]] == [
        None, None, "unsafe_format", "protected", "no_replacement", "category"]
    payload = dict(plan_id=view["plan_id"], approved=True, ids=[1, 2])
    for invalid in (dict(payload, approved=False), dict(payload, plan_id=""), dict(payload, ids=[1, 1]),
                    dict(payload, ids=[1, 3]), dict(payload, ids=[True])):
        assert client.post(BASE + "/apply", json=invalid).status_code >= 400
    action = dict(plan_id=view["plan_id"], id=1, status="accepted", reason="checked")
    updated = client.post(GUI + "/decide", json=action).json()
    assert client.post(BASE + "/apply", json=payload).status_code == 409
    payload.update(plan_id=updated["plan_id"])
    save.assert_not_called()
    save.return_value = False
    assert client.post(BASE + "/apply", json=payload).json()["detail"] == "verification_failed"
    save.side_effect = ValueError("archive_failed")
    assert client.post(BASE + "/apply", json=payload).json()["detail"] == "archive_failed"
    assert len(client.get(GUI + "/history").json()["history"]) == 1
    save.side_effect = None
    save.return_value = True
    assert client.post(BASE + "/apply", json=payload).json()["applied"] == [1, 2]
    assert client.post(BASE + "/apply", json=payload).status_code == 409
    assert [h["actor"] for h in client.get(GUI + "/history").json()["history"]] == ["gui","agent","agent"]


def test_conflicts_require_resolution_and_source_changes_block_writes(review):
    client, doc, save = review
    body = report(client, 1)
    body["entries"][0]["findings"] = [finding("甲"), finding("乙")]
    view = client.post(BASE + "/submit", json=body).json()
    assert all(i["blocked_reason"] == "conflict" for i in view["findings"])
    view = client.post(GUI + "/decide", json=dict(id=2, plan_id=view["plan_id"],
                                                 status="dismissed", reason="wrong")).json()
    assert view["findings"][0]["eligible"]
    doc["rows"][0]["source"] += " changed"
    assert client.post(GUI + "/apply", json=dict(ids=[1], approved=True,
                                                 plan_id=view["plan_id"])).status_code == 409
    save.assert_not_called()


def test_event_and_duplicates(review):
    client, doc, _ = review
    for row, key in zip(doc["rows"], ["evt.8.t", "evt.8.a", "evt.9.a", "dupe", "dupe"]):
        row.update(key=key)
    doc["rows"][4]["occurrence"] = 2
    client.post(BASE + "/submit", json=report(client))
    doc["rows"][0]["target"] += "!"
    doc["rows"][3]["target"] += "!"
    assert [e["state"] for e in client.get(BASE).json()["entries"][:5]] == [
        "stale", "stale", "clean", "stale", "stale"]


def test_agent_to_gui_end_to_end(tmp_path, monkeypatch):
    from unittest.mock import MagicMock
    from scripts.core import archive_manager
    from scripts.core.services.proofreading_service import ProofreadingService

    monkeypatch.setattr(api.app_settings, "APP_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(archive_manager, "MODS_CACHE_DB_PATH", str(tmp_path / "archive.sqlite"))
    source = tmp_path / "mod/localization/english/demo_l_english.yml"
    target = tmp_path / "out/localization/simp_chinese/demo_l_simp_chinese.yml"
    for path in (source, target):
        path.parent.mkdir(parents=True)
    source.write_bytes('l_english:\r\n demo.1.t:0 "Original"\r\n demo.1.a:0 "Ok"\r\n'.encode("utf-8-sig"))
    original = 'l_simp_chinese:\r\n demo.1.t:0 "草稿" # retain\r\n demo.1.a:0 "好"\r\n'
    target.write_bytes(original.encode("utf-8-sig"))
    manager = MagicMock()
    manager.get_project_files = AsyncMock(return_value=[
        dict(file_id="f", file_type="translation", file_path=str(target)),
        dict(file_id="s", file_type="source", file_path=str(source))])
    manager.get_project = AsyncMock(return_value=dict(name="Demo", source_language="en",
                                                      source_path=str(tmp_path / "mod"), game_id="vic3"))
    archive = archive_manager.ArchiveManager()
    try:
        mod = archive.get_or_create_mod_entry("Demo", "p")
        keys = [{"key_part": "demo.1.t:0"}, {"key_part": "demo.1.a:0"}]
        data = dict(filename=source.name, file_path=str(source), texts_to_translate=["Original", "Ok"])
        version = archive.create_source_version(mod, [dict(data, key_map=dict(enumerate(keys)))])
        archive.archive_translated_results(version, {str(source): ["草稿", "好"]},
                                           [dict(data, key_map=keys)], "zh-CN")
        monkeypatch.setattr(api, "proofreading_service", ProofreadingService(manager, archive))
        client = TestClient(app)
        body = report(client, 2)
        assert len(body["entries"]) == 2, client.get(BASE).text
        body["entries"][0]["findings"] = [finding("定稿")]
        view = client.post(BASE + "/submit", json=body).json()
        assert "findings" in view and view["findings"][0]["eligible"], view
        assert target.read_bytes() == original.encode("utf-8-sig")
        result = client.post(GUI + "/apply", json=dict(ids=[1], approved=True, plan_id=view["plan_id"]))
        assert result.status_code == 200, result.text
        assert target.read_bytes() == original.replace("草稿", "定稿").encode("utf-8-sig")
        assert archive.get_entries(project_id="p", file_path=str(source), language="zh-CN")[0]["translation"] == "定稿"
        manager.update_file_status_with_kanban_sync.assert_not_called()
        view = client.get(BASE).json()
        assert view["coverage"]["stale"] == 2
        assert view["findings"][0]["status"] == "applied"
    finally:
        archive.close()


def test_partial_edit_and_event_dependents(review):
    client, doc, save = review
    doc["rows"][0].update(key="evt.2.a:0", source="Support them", target="反对他们")
    doc["rows"][1].update(key="evt.2.b:0", source="Oppose landowners", target="反对地主")
    body = report(client, 2)
    proposal = dict(finding(None), edit={"find": "反对", "replace": "支持"})
    body["entries"][0]["findings"] = [proposal]
    view = client.post(BASE + "/submit", json=body).json()
    assert view["findings"][0]["replacement"] == "支持他们"
    proposal["edit"]["find"] = "不存在"
    assert client.post(BASE + "/preview", json=body).json()["checks"][0]["error"] == "unresolved_edit"
    doc["rows"][1]["source"] = "Oppose unions"
    assert client.get(BASE).json()["coverage"]["stale"] == 2
    save.assert_not_called()


def test_validation_hints_are_scoped_and_never_count_as_reviews(review, monkeypatch):
    from unittest.mock import MagicMock
    client, _, save = review
    manager = MagicMock()
    manager.get_project = AsyncMock(return_value={"source_path": "fixture"})
    manager.get_project_files = AsyncMock(return_value=[
        dict(file_id="f", file_type="translation", file_path="mod/f.yml"),
        dict(file_id="other", file_type="translation", file_path="other/f.yml")])
    monkeypatch.setattr(api.proofreading_service, "project_manager", manager)
    issues = [dict(file_name=name, requires_human_review=True, key="name1")
              for name in ("mod/f.yml", "f.yml", "other/f.yml")]
    monkeypatch.setattr(api.ValidationSidecarService, "load_status", lambda *_: dict(issues=issues))
    report_data = client.get(BASE + "/validation").json()
    assert report_data["summary"]["human_review_items"] == 1
    assert not report_data["revision_verified"]
    assert client.get(BASE).json()["coverage"]["reviewed"] == 0
    save.assert_not_called()


def test_format_evidence_allows_variable_reordering_and_reports_scope(review):
    client, doc, _ = review
    doc["rows"][0].update(source="#bold France#! today $AA$ $BB$", target="#bold 今日法国#! $AA$ $BB$")
    data = client.get(BASE).json()["entries"][0]
    assert data["source_spans"] == ["France"] and data["target_spans"] == ["今日法国"]
    assert data["unresolved_references"] == ["AA", "BB"]
    body = report(client, 1)
    body["entries"][0]["findings"] = [finding("今日#bold 法国#! $BB$ $AA$", "format")]
    assert client.post(BASE + "/submit", json=body).json()["findings"][0]["eligible"]


def test_failure_to_record_applied_discloses_disk_state(review, monkeypatch):
    client, _, save = review
    body = report(client, 1)
    body["entries"][0]["findings"] = [finding()]
    view = client.post(BASE + "/submit", json=body).json()

    def fail(*args):
        raise api.ReviewStorageError("storage offline")

    monkeypatch.setattr(api.ReviewReceipts, "decide", fail)
    result = client.post(BASE + "/apply", json=dict(ids=[1], approved=True, plan_id=view["plan_id"]))
    assert result.status_code == 503 and result.json()["detail"] == "saved_receipt_failed"
    save.assert_awaited_once()


@pytest.mark.asyncio
async def test_review_and_ordinary_save_share_a_document_lock(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from scripts.routers import proofreading

    target = SimpleNamespace(project_id="p", file_id="f")
    save = AsyncMock()
    monkeypatch.setattr(proofreading, "_save_proofread_data", save)
    monkeypatch.setattr(api, "load_document", AsyncMock(return_value={}))
    async with api.session("p", "f"):
        task = asyncio.create_task(proofreading.save_proofread_data(target))
        await asyncio.sleep(0)
        save.assert_not_awaited()
        await proofreading.save_proofread_data(SimpleNamespace(project_id="p", file_id="other"))
        save.assert_awaited_once()
    await asyncio.wait_for(task, timeout=1)
    assert save.await_count == 2


def test_handoff_points_to_real_loopback_socket_and_reuses_schema(review):
    client, _, _ = review
    url = client.get("/api/translation-review/endpoint", headers={"host": "not-remis.test"}).json()["url"]
    assert url.startswith("http://127.0.0.1:") and url.endswith("/api/agent")
    guide = client.get("/api/agent/translation-review/guide").json()
    assert api.Submission.model_validate(guide["report"]).entries[0].findings[0].edit
    assert client.get(BASE).json()["coverage"]["reviewed"] == 0


def test_review_preserves_existing_quotes_only(review):
    client, doc, _ = review
    for i in range(3):
        doc["rows"][i].update(source="“Retro” reforms", target='"Retro" changes')
    body = report(client, 3)
    for entry, edit in zip(body["entries"], ['"Retro" reforms', 'Retro reforms', '"Retro" "reforms"']):
        entry["findings"] = [finding(edit)]
    view = client.post(BASE + "/submit", json=body).json()
    assert [f["blocked_reason"] for f in view["findings"]] == [None, "unsafe_format", "unsafe_format"]


def context_request(client):
    body = report(client)
    body["entries"][0]["findings"] = [finding("甲")]
    body["entries"][1]["findings"] = [finding("乙")]
    plan = client.post(BASE + "/submit", json=body).json()
    selection = dict(plan_id=plan["plan_id"], ids=[2, 1])
    preview = client.post(BASE + "/context-preview", json=selection).json()
    rows = [{k: row[k] for k in ("key", "occurrence", "fingerprint")} for row in preview["entries"]]
    return selection, dict(selection, entries=rows, reviewer="lead", preview_id=preview["preview_id"])


def test_preapproval_requires_exact_review_and_verified_readback(review):
    client, doc, save = review
    selection, confirmation = context_request(client)
    preview = client.post(BASE + "/context-preview", json=selection).json()
    assert preview["changed"] == 2 and preview["related"] == 1
    assert [e["target"] for e in preview["entries"]] == ["甲", "乙", "使用$name0$"]
    assert client.post(BASE + "/context-preview", json=dict(selection, ids=[1])).status_code == 409
    for bad in (dict(preview_id="bad"), dict(entries=confirmation["entries"][:2]),
                dict(entries=[confirmation["entries"][0]] * 3)):
        assert client.post(BASE + "/context-confirm", json={**confirmation, **bad}).status_code == 409
    assert not client.get(BASE).json()["context_review"]
    before = client.get(BASE).json()
    assert client.post(BASE + "/context-confirm", json=confirmation).status_code == 200
    plan = client.get(GUI + "?compact=true").json()
    assert plan["context_review"] == dict(changed=2, related=1, reviewer="lead")
    assert plan["coverage"] == before["coverage"] and plan["plan_id"] == before["plan_id"]
    save.assert_not_called()

    def write(*args):
        doc["revision"] = "after"
        doc["rows"][0]["target"] = "甲"
        doc["rows"][1]["target"] = "乙"
        return True

    save.side_effect = write
    response = client.post(GUI + "/apply", json=dict(selection, approved=True, ids=[1, 2]))
    assert response.json()["verified"]
    view = client.get(BASE).json()
    assert view["coverage"]["clean"] == 18
    assert view["coverage"]["stale"] == 0
    assert [row["reviewer"] for row in view["entries"][:4]] == ["lead"] * 3 + ["A"]
    assert all(item["status"] == "applied" for item in view["findings"])
    assert not view["context_review"]
    doc["rows"][0]["target"] = "later"
    assert client.get(BASE).json()["coverage"]["stale"] == 2


@pytest.mark.parametrize("mode", ["partial", "mismatch", "drift"])
def test_preapproval_never_carries_over_to_a_different_result(review, mode):
    client, doc, save = review
    selection, confirmation = context_request(client)
    assert client.post(BASE + "/context-confirm", json=confirmation).is_success
    if mode == "drift":
        doc["rows"][2]["source"] += "!"
        assert not client.get(BASE).json()["context_review"]
        assert client.post(BASE + "/apply", json=dict(selection, approved=True)).status_code == 409
        save.assert_not_called()
        return

    def write(*args):
        doc["rows"][0]["target"] = "甲"
        if mode == "mismatch":
            doc["rows"][1]["target"] = "乙"
            doc["rows"][2]["source"] += "!"
        return True

    save.side_effect = write
    if mode == "partial":
        selection["ids"] = [1]
    response = client.post(BASE + "/apply", json=dict(selection, approved=True))
    assert response.status_code == (200 if mode == "partial" else 409)
    if mode == "mismatch":
        assert response.json()["detail"] == "verification_failed"
    view = client.get(BASE).json()
    assert view["coverage"]["stale"] >= 2
    assert all(row["reviewer"] != "lead" for row in view["entries"])


def test_context_cannot_hide_an_unresolved_neighbor(review):
    client, _, _ = review
    body = report(client)
    body["entries"][0]["findings"] = [finding("甲")]
    body["entries"][2]["findings"] = [finding(None, "uncertain")]
    view = client.post(BASE + "/submit", json=body).json()
    result = client.post(BASE + "/context-preview", json=dict(plan_id=view["plan_id"], ids=[1]))
    assert result.json()["detail"] == "unresolved_context"
