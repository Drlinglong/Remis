import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from zipfile import ZipFile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from scripts.core import translation_diagnostics as diag
from scripts.routers.diagnostics import router


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    with TestClient(app, base_url="http://127.0.0.1:1453") as test:
        yield test


def _archive(client, categories, task_id="one"):
    response = client.post("/api/diagnostics/export", json={"categories": categories, "task_id": task_id})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    return ZipFile(BytesIO(response.content))


def test_scrub_on_disk_and_again_on_export(client):
    diag.start_task("one")
    with diag.task_scope("one"), diag.batch_scope(batch_id=7):
        diag.record("payloads", "request", body={
            "apiKey": "dummyvalue", "extra_headers": {"authorization": "dummyvalue"},
            "messages": [{"content": r"C:\Users\dummyvalue\Mods\文件 $COUNT$ [Scope] #P 1#!"
                          " https://dummyvalue@localhost/path?q=dummyvalue sk-dummyvalue"}],
            "nested": [{"refresh_token": "dummyvalue", "proxy": "dummyvalue"}],
        })
    path = diag.task_dir("one") / "payloads.jsonl"
    line = path.read_text(encoding="utf-8")
    assert "dummyvalue" not in line
    assert "文件 $COUNT$ [Scope] #P 1#!" in line
    assert json.loads(line)["batch"]["batch_id"] == 7
    with path.open("a", encoding="utf-8") as stream:
        stream.write('{"text":"Authorization: Bearer dummyvalue"}\n{"partial":')
    with _archive(client, ["environment", *diag.CATEGORIES]) as archive:
        assert b"dummyvalue" not in archive.read("payloads.jsonl")
        assert json.loads(archive.read("manifest.json"))["records"]["payloads"] == 2
        assert "remis" in json.loads(archive.read("environment.json"))


def test_no_cross_task_or_category_export(client):
    def write(task):
        diag.start_task(task)
        with diag.task_scope(task):
            for category in diag.CATEGORIES:
                diag.record(category, category, marker=task, model="private-model")
        diag.finish_task(task, "completed")

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(write, ["one", "two"]))
    assert not diag.active("events")
    assert len(client.get("/api/diagnostics/tasks").json()["tasks"]) == 2
    with _archive(client, ["events"]) as archive:
        assert set(archive.namelist()) == {"manifest.json", "events.jsonl"}
        events = [json.loads(line) for line in archive.read("events.jsonl").splitlines()]
        assert events[1]["data"] == {"marker": "one"}
        assert [row["event"] for row in events] == ["task_started", "events", "task_finished"]
    with _archive(client, ["environment"], None) as archive:
        assert set(archive.namelist()) == {"manifest.json", "environment.json"}
    for category in ("texts", "prompts", "usage"):
        invalid = [name for name in diag.CATEGORIES if name != category]
        assert client.post("/api/diagnostics/export", json={"task_id": "one", "categories": invalid}).status_code == 400


def test_reject_untrusted_paths_and_origins(client):
    for task, categories, code in [(None, ["events"], 400), ("../a", ["events"], 400),
                                   ("one", ["../file"], 400), ("unknown", ["texts"], 404)]:
        assert client.post("/api/diagnostics/export", json={"task_id": task, "categories": categories}).status_code == code
    assert client.get("/api/diagnostics/tasks", headers={"origin": "https://untrusted.example"}).status_code == 403
    assert client.get("/api/diagnostics/tasks", headers={"host": "untrusted.example"}).status_code == 403
    for origin in ("http://tauri.localhost", "http://127.0.0.1:5174"):
        assert client.get("/api/diagnostics/tasks", headers={"origin": origin}).status_code == 200


def test_cleanup_uses_end_time_and_skips_running_or_foreign_files(monkeypatch):
    now = diag._now()
    monkeypatch.setattr(diag, "_now", lambda: now)
    for task in ("old", "long", "running"):
        diag.start_task(task)
        with diag.task_scope(task):
            diag.record("texts", "example")
    unrelated = diag._root().parent / "receipt.json"
    unrelated.write_text("{}", encoding="utf-8")
    diag.finish_task("old", "failed")
    now += timedelta(days=29)
    diag.finish_task("long", "completed")
    now += timedelta(days=2)
    diag.cleanup()
    assert not diag.task_dir("old").exists()
    assert {row["id"] for row in diag.list_tasks()} == {"long", "running"}
    assert unrelated.is_file()


def test_recording_failure_is_nonfatal(monkeypatch):
    def error():
        raise OSError("read-only")

    monkeypatch.setattr(diag, "_root", error)
    diag.start_task("one")
    with diag.task_scope("one"):
        diag.record("events", "started")
    diag.finish_task("one", "failed")


def test_failure_includes_location_without_exception_body(client, monkeypatch):
    from scripts.core.services import translation_task_runtime as runtime

    monkeypatch.setattr(runtime.task_state, "update_task", lambda *args, **kwargs: None)
    diag.start_task("one")
    with diag.task_scope("one"):
        try:
            raise ValueError("private source from failed request")
        except ValueError as error:
            runtime.finalize_translation_task("one", "failed", error=error)
    with _archive(client, ["events"]) as archive:
        content = archive.read("events.jsonl")
        assert b"private source" not in content
        failure = json.loads(content.splitlines()[-1])["data"]
        assert failure["error_type"] == "ValueError"
        assert failure["frames"][-1]["file"] == "test_translation_diagnostics.py"


def test_file_failure_and_batch_indices_are_scoped(client):
    from types import SimpleNamespace
    from scripts.core.translation_diagnostic_texts import batch_diagnostics, file_output

    file = SimpleNamespace(file_path="example.yml", target_lang={"code": "zh"},
                           translation_entry_indices=[2, 7, 8], texts_to_translate=["a", "b", "c"])
    batch = SimpleNamespace(file_task=file, batch_index=1, start_index=1, end_index=3,
                            texts=["b", "c"], translated_texts=["乙", "丙"], failed=False, fell_back_to_source=False)
    diag.start_task("one")
    with diag.task_scope("one"):
        with batch_diagnostics(batch):
            pass
        with pytest.raises(OSError), file_output("example.yml", lambda index: "model"):
            raise OSError("private failure")
    with _archive(client, ["events", "texts"]) as archive:
        assert json.loads(archive.read("texts.jsonl"))["data"]["source_indices"] == [7, 8]
        events = archive.read("events.jsonl")
        assert b"file_write_error" in events and b"private failure" not in events


def test_unlocatable_legacy_entry_not_reported_as_written(client):
    from scripts.core.file_builder import patch_file_content
    from scripts.core.translation_diagnostic_texts import file_output, record_written_entries

    diag.start_task("one")
    lines = ['l_english:\n', ' entry:0 "missing end\n']
    keys = {0: {"line_num": 1, "key_part": "entry:0"}}
    with diag.task_scope("one"), file_output("example.yml", lambda index: "model"):
        result = patch_file_content(lines, ["old"], ["new"], keys, "l_english", "l_french")
        assert result[1] == lines[1]
        record_written_entries(["old"], ["new"], keys, {"code": "fr"}, "output.yml")
    with _archive(client, ["events", "texts"]) as archive:
        entry = json.loads(archive.read("texts.jsonl"))["data"]["entries"][0]
        assert entry["origin"] == "not_written" and entry["translation"] is None
        assert b"legacy_span_missing" in archive.read("events.jsonl")
