import pytest
import json
import os
import sqlite3
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient
from scripts.routers import projects as projects_router
from scripts.schemas.project import IncrementalUpdateRequest
from scripts.shared.state import tasks
from scripts.web_server import app
from scripts.core.db_migrations import migrate_main_database
from scripts.core.project_manager import ProjectManager
from scripts.core.repositories.context_archive_repository import ContextArchiveRepository

# We Mock the project_manager in the router module
@pytest.fixture
def mock_project_manager():
    with patch("scripts.routers.projects.project_manager", new_callable=MagicMock) as mock:
        # Configure methods to be async
        mock.get_projects = AsyncMock()
        mock.get_project = AsyncMock()
        mock.get_project_files = AsyncMock(return_value=[])
        mock.create_project = AsyncMock()
        mock.refresh_project_files = AsyncMock(return_value={
            "project_id": "proj-1",
            "files": [],
            "file_count": 0,
            "scanned_paths": [],
            "warnings": [],
        })
        mock.repair_project_metadata = AsyncMock()
        mock.upload_project_translations = AsyncMock()
        mock.update_project_files_to_db = AsyncMock()
        mock.update_file_status_with_kanban_sync = AsyncMock()
        mock.update_project_metadata = AsyncMock()
        mock.update_project_status = AsyncMock()
        mock.update_project_notes = AsyncMock()
        mock.update_source_path = AsyncMock()
        yield mock

def test_read_projects(mock_project_manager):
    # Setup mock return value
    mock_project_manager.get_projects.return_value = [
        {"project_id": "1", "name": "Test Project", "status": "active"}
    ]
    
    client = TestClient(app)
    response = client.get("/api/projects")
    
    assert response.status_code == 200
    assert response.json() == [{"project_id": "1", "name": "Test Project", "status": "active"}]
    mock_project_manager.get_projects.assert_called_once()


def test_delete_keeps_v2_only_project_and_source_files(tmp_path, monkeypatch):
    db = str(tmp_path / "v2.sqlite")
    source = tmp_path / "source"
    source.mkdir()
    original = source / "source.yml"
    original.write_text("original", encoding="utf-8")
    migrate_main_database(db)
    with sqlite3.connect(db) as conn:
        conn.execute(
            "INSERT INTO projects (project_id, name, game_id, source_path, source_language, status) "
            "VALUES ('p', 'Fixture', 'victoria3', ?, 'en', 'active')",
            (str(source),),
        )
        conn.execute("""
            INSERT INTO context_tree_v2_trees
                (tree_id, project_id, source_snapshot_hash, schema_version, prompt_version)
            VALUES ('tree', 'p', 'snapshot', 'context-tree-v2', 'prompt-v2')
        """)
    monkeypatch.setattr(projects_router, "project_manager", ProjectManager(db_path=db))
    blocked = TestClient(app).delete("/api/project/p?delete_files=true")
    assert blocked.status_code == 409
    assert "Archive the project" in blocked.json()["detail"]
    assert original.read_text(encoding="utf-8") == "original"
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT project_id FROM projects WHERE project_id='p'").fetchone() == ("p",)
        assert conn.execute("SELECT project_id FROM context_tree_v2_trees").fetchall() == [("p",)]


def test_project_delete_preserves_context_until_explicit_removal(tmp_path, monkeypatch):
    db = str(tmp_path / "projects.sqlite")
    source = tmp_path / "source"
    source.mkdir()
    migrate_main_database(db)
    with sqlite3.connect(db) as conn:
        conn.execute(
            "INSERT INTO projects (project_id, name, game_id, source_path, source_language, status) "
            "VALUES ('p', 'Fixture', 'victoria3', ?, 'en', 'active')",
            (str(source),),
        )
        conn.execute("""
            INSERT INTO context_analysis_runs
                (run_id, project_id, source_snapshot_hash, config_fingerprint, phase, status, created_at, updated_at)
            VALUES ('r', 'p', 'hash', 'cfg', 'extraction', 'failed', '2026-01-01', '2026-01-01')
        """)
    monkeypatch.setattr(projects_router, "project_manager", ProjectManager(db_path=db))
    client = TestClient(app)
    blocked = client.delete("/api/project/p?delete_files=true")
    assert blocked.status_code == 409
    assert "Mod Context archive" in blocked.json()["detail"]
    assert source.is_dir()

    assert ContextArchiveRepository(db).remove_project_archive("p")["removed"]
    assert client.delete("/api/project/p").status_code == 200
    assert client.delete("/api/project/p").status_code == 404
    assert source.is_dir()


def test_upload_translations_exposes_archive_write_failure(mock_project_manager):
    failure = {
        "status": "error", "code": "archive_write_failed",
        "message": "Translation archive write failed; the source snapshot was retained.",
        "version_id": 1, "archived_languages": 0,
    }
    mock_project_manager.upload_project_translations.return_value = failure
    response = TestClient(app).post("/api/project/proj-1/upload-translations")
    assert response.status_code == 500
    assert response.json() == {"detail": failure}


def test_refresh_returns_transient_manifest(mock_project_manager):
    client = TestClient(app)
    response = client.post("/api/project/proj-1/refresh")

    assert response.status_code == 200
    assert response.json() == {
        "status": "success",
        "project_id": "proj-1",
        "files": [],
        "file_count": 0,
        "scanned_paths": [],
        "warnings": [],
    }
    mock_project_manager.refresh_project_files.assert_awaited_once_with("proj-1")


def test_upload_translations_returns_structured_source_scan_failure(
    mock_project_manager,
):
    failure = {
        "status": "error",
        "code": "source_scan_failed",
        "message": "Source scan found invalid or unreadable files. No archive changes were written.",
        "scanned_file_count": 2,
        "issue_count": 1,
        "issues": [{
            "file_path": "localization/english/broken_l_english.yml",
            "code": "unterminated_value",
            "message": "Localization value has no closing quote.",
            "line_number": 2,
            "key": "broken.key:0",
            "error_type": None,
        }],
    }
    mock_project_manager.upload_project_translations.return_value = failure

    response = TestClient(app).post("/api/project/proj-1/upload-translations")

    assert response.status_code == 422
    assert response.json() == {"detail": failure}
    mock_project_manager.upload_project_translations.assert_awaited_once_with("proj-1")

def test_create_project_invalid_path(mock_project_manager):
    # The router checks os.path.exists before calling manager.create_project (synchronously)
    # So this tests the Router's validation logic which relies on real filesystem (which says path doesn't exist)
    client = TestClient(app)
    response = client.post("/api/project/create", json={
        "name": "Test Project",
        "folder_path": "C:/NonExistentPath/Mod",
        "game_id": "stellaris",
        "source_language": "english"
    })
    
    assert response.status_code == 404

def test_create_project_defaults_to_copy_mode(mock_project_manager):
    mock_project_manager.create_project.return_value = {
        "project_id": "proj-1",
        "name": "Test Project",
        "source_path": "C:/Mods/TestProject",
    }

    client = TestClient(app)
    with patch("scripts.routers.projects.os.path.exists", return_value=True):
        response = client.post("/api/project/create", json={
            "name": "Test Project",
            "folder_path": "C:/Mods/TestProject",
            "game_id": "stellaris",
        })

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    mock_project_manager.create_project.assert_awaited_once_with(
        "Test Project",
        "C:/Mods/TestProject",
        "stellaris",
        "en",
        import_mode="copy",
    )


def test_run_incremental_update_background_marks_task_completed(monkeypatch, tmp_path):
    task_id = "task-1"
    project_id = "project-1"
    request = IncrementalUpdateRequest(project_id=project_id, target_lang_codes=["zh-CN"])
    tasks.clear()
    tasks[task_id] = {"status": "pending", "log": []}

    async def fake_run_incremental_update_workflow(passed_request, progress_callback):
        assert passed_request.project_id == project_id
        progress_callback(
            {
                "percent": 55,
                "stage": "Translating",
                "stage_code": "translating",
                "message": "Working...",
            }
        )
        return {
            "status": "success",
            "summary": {"total": 3, "changed": 1},
            "file_summaries": [{"file": "demo.yml", "status": "changed"}],
            "telemetry": {"languages": [{"target_lang": "zh-CN", "written": 1}]},
            "output_dir": str(tmp_path / "zh-CN-demo"),
            "output_dirs": [str(tmp_path / "zh-CN-demo")],
            "warnings": ["warning-1"],
            "warning_count": 1,
            "source_advancement": {
                "mode": "managed_copy",
                "source_path": str(tmp_path / "managed-demo"),
            },
            "workshop_issue_exports": [
                {
                    "issue_count": 2,
                    "issues_path": str(tmp_path / "zh-CN-demo" / "workshop_issues.json"),
                }
            ],
        }

    workflow_log_path = str(tmp_path / "zh-CN-demo" / "incremental_update.log")
    write_logs = MagicMock(return_value=[workflow_log_path])
    ws_push = MagicMock()
    monkeypatch.setattr(
        projects_router.project_manager,
        "run_incremental_update_workflow",
        fake_run_incremental_update_workflow,
    )
    monkeypatch.setattr(projects_router, "_write_incremental_logs", write_logs)
    monkeypatch.setattr("scripts.shared.ws_manager.ws_manager.sync_send_task_update", ws_push)

    projects_router.run_incremental_update_background(task_id, project_id, request)

    assert tasks[task_id]["status"] == "completed"
    assert tasks[task_id]["progress"]["percent"] == 100
    assert tasks[task_id]["progress"]["stage_code"] == "completed"
    assert tasks[task_id]["summary"] == {"total": 3, "changed": 1}
    assert tasks[task_id]["warning_count"] == 1
    assert tasks[task_id]["output_dirs"] == [str(tmp_path / "zh-CN-demo")]
    assert "Working..." in tasks[task_id]["log"]
    assert "Incremental update completed successfully." in tasks[task_id]["log"]
    assert "Runtime translation warnings: 1." in tasks[task_id]["log"]
    assert any("Post-build validation issues: 2." in line for line in tasks[task_id]["log"])
    assert any("Workshop issue sidecar generated:" in line for line in tasks[task_id]["log"])
    assert tasks[task_id]["result"]["types"] == ["files", "change_summary", "workflow_log"]
    assert workflow_log_path in tasks[task_id]["result"]["output_paths"]
    assert tasks[task_id]["result"]["metadata"]["workflow_log_paths"] == [workflow_log_path]
    assert tasks[task_id]["result"]["metadata"]["project_id"] == project_id
    assert tasks[task_id]["result"]["metadata"]["summary_code"] == "incremental_translation_completed"
    assert tasks[task_id]["result"]["metadata"]["processed_file_count"] == 1
    assert tasks[task_id]["result"]["metadata"]["source_advancement"] == {
        "mode": "managed_copy",
        "source_path": str(tmp_path / "managed-demo"),
    }
    write_logs.assert_called_once_with(
        [str(tmp_path / "zh-CN-demo")],
        tasks[task_id]["log"],
        {"languages": [{"target_lang": "zh-CN", "written": 1}]},
    )
    assert ws_push.call_count >= 2


def test_incremental_failure_replaces_stale_translating_stage(monkeypatch):
    task_id = "task-failed"
    project_id = "project-1"
    request = IncrementalUpdateRequest(project_id=project_id, target_lang_codes=["zh-CN"])
    tasks.clear()
    tasks[task_id] = {"status": "pending", "log": []}

    async def fake_failed_workflow(_request, progress_callback):
        progress_callback({
            "percent": 60,
            "stage": "Translating",
            "stage_code": "translating",
            "message": "Translating...",
        })
        return {
            "status": "error",
            "message": "provider returned an invalid payload",
        }

    monkeypatch.setattr(
        projects_router.project_manager,
        "run_incremental_update_workflow",
        fake_failed_workflow,
    )
    monkeypatch.setattr(
        "scripts.shared.ws_manager.ws_manager.sync_send_task_update",
        MagicMock(),
    )

    projects_router.run_incremental_update_background(task_id, project_id, request)

    failed = tasks[task_id]
    assert failed["status"] == "failed"
    assert failed["progress"]["stage"] == "Failed"
    assert failed["progress"]["stage_code"] == "failed"
    assert failed["message"] == "Incremental translation failed."
    assert "Return to Incremental Translation" in failed["attention_reason"]
    assert (
        failed["attention_reason_code"]
        == "incremental_translation_failed_review_diagnostics"
    )
    assert failed["log"][-1] == "Incremental translation failed."
    assert all("invalid payload" not in line for line in failed["log"])



def test_incremental_archive_failure_survives_task_reload(tmp_path, monkeypatch, mock_project_manager):
    from scripts.core.repositories.task_repository import TaskRepository
    from scripts.core.services.incremental_result_service import archive_failure_result
    from scripts.shared import task_state

    db = str(tmp_path / "tasks.sqlite")
    output = tmp_path / "saved-output"
    output.mkdir()
    migrate_main_database(db)
    repository = TaskRepository(db)
    task_id = "archive-failed"
    project_id = "project-1"
    request = IncrementalUpdateRequest(project_id=project_id, target_lang_codes=["fr"])
    monkeypatch.setattr("scripts.shared.ws_manager.ws_manager.sync_send_task_update", MagicMock())

    def fail_archive():
        # The result constructor runs in the workflow's archive exception handler.
        try:
            raise sqlite3.OperationalError("injected storage error")
        except sqlite3.OperationalError:
            return archive_failure_result(target_lang="fr", output_dirs=[str(output)], exports=[], warnings=[])

    mock_project_manager.run_incremental_update_workflow = AsyncMock(return_value=fail_archive())
    previous_repository = task_state.get_repository()
    previous_tasks = dict(tasks)
    try:
        task_state.configure_repository(repository)
        task_state.create_task(task_id, fields={"kind": "incremental_translation", "project_id": project_id})
        projects_router.run_incremental_update_background(task_id, project_id, request)

        task_state.configure_repository(TaskRepository(db), hydrate=True, replace=True)
        response = TestClient(app).get(f"/api/tasks/{task_id}")
        assert response.status_code == 200
        detail = response.json()
        assert detail["status"] == "failed"
        assert detail["attention_reason_code"] == "archive_write_failed"
        assert detail["result"]["output_paths"] == [str(output)]
        assert detail["result"]["metadata"] == {
            "summary_code": "archive_write_failed",
            "target_lang": "fr",
            "retryable": True,
        }
    finally:
        task_state.configure_repository(previous_repository)
        tasks.clear()
        tasks.update(previous_tasks)


def test_incremental_task_records_exact_workflow_context(mock_project_manager, monkeypatch):
    client = TestClient(app)
    tasks.clear()
    mock_project_manager.get_project.return_value = {
        "project_id": "project-1",
        "name": "Test Project",
        "game_id": "stellaris",
        "source_path": "C:/Mods/Test Project",
        "source_language": "en",
    }
    monkeypatch.setattr(projects_router, "run_incremental_update_background", MagicMock())

    response = client.post(
        "/api/project/project-1/incremental-update",
        json={
            "project_id": "project-1",
            "target_lang_codes": ["zh-CN"],
            "dry_run": True,
        },
    )

    assert response.status_code == 200
    task = tasks[response.json()["task_id"]]
    assert task["project_id"] == "project-1"
    assert task["workflow_context"] == {
        "mode": "pre_scan",
        "project_id": "project-1",
        "context_resolution": {
            "code": "project_context_degraded",
            "reason_code": "context_release_missing",
            "requested_mode": "archive",
            "effective_mode": "glossaries",
            "warnings": ["project_glossary_empty", "context_release_missing"],
        },
    }


def test_write_incremental_logs_returns_explicit_artifact_paths(tmp_path):
    first_output = tmp_path / "first"
    second_output = tmp_path / "second"

    written = projects_router._write_incremental_logs(
        [str(first_output), str(second_output)],
        ["Queued", "Completed"],
        {"warning_count": 0},
    )

    assert written == [
        str(first_output / "incremental_update.log"),
        str(second_output / "incremental_update.log"),
    ]
    assert "# Incremental Update Log" in (first_output / "incremental_update.log").read_text(encoding="utf-8")
    assert "Completed" in (second_output / "incremental_update.log").read_text(encoding="utf-8")


def test_update_project_status_rejects_unknown_status(mock_project_manager):
    client = TestClient(app)

    response = client.post("/api/project/proj-1/status", json={"status": "half_deleted"})

    assert response.status_code == 422
    mock_project_manager.update_project_status.assert_not_awaited()


def test_update_project_status_returns_watch_lifecycle_counts(mock_project_manager):
    tasks.clear()
    mock_project_manager.update_project_status.return_value = {
        "project_id": "proj-1",
        "previous_status": "active",
        "status": "archived",
        "paused_watch_count": 2,
        "restored_watch_count": 0,
    }
    client = TestClient(app)

    response = client.post("/api/project/proj-1/status", json={"status": "archived"})

    assert response.status_code == 200
    assert response.json()["lifecycle"]["paused_watch_count"] == 2
    mock_project_manager.update_project_status.assert_awaited_once_with(
        "proj-1",
        "archived",
    )


def test_archive_project_returns_exact_blocking_task(mock_project_manager):
    tasks.clear()
    projects_router.task_state.create_task(
        "workshop-task-1",
        status="running",
        fields={"kind": "agent_workshop", "project_id": "proj-1"},
        dedupe_key="project_translation_write:proj-1",
        reject_duplicate=True,
    )
    client = TestClient(app)

    response = client.post("/api/project/proj-1/status", json={"status": "archived"})

    assert response.status_code == 409
    assert response.json()["detail"] == {
        "code": "project_busy",
        "message": "Wait for the active project operation before archiving.",
        "project_id": "proj-1",
        "blocking_task_id": "workshop-task-1",
        "allowed_actions": ["view_task"],
    }
    mock_project_manager.update_project_status.assert_not_awaited()


def test_update_file_status_rejects_unknown_status(mock_project_manager):
    client = TestClient(app)

    response = client.put(
        "/api/project/proj-1/file/file-1/status",
        json={"status": "half_done"},
    )

    assert response.status_code == 422
    mock_project_manager.update_file_status_with_kanban_sync.assert_not_awaited()


def test_update_file_status_accepts_legacy_translated_status(mock_project_manager):
    client = TestClient(app)

    response = client.put(
        "/api/project/proj-1/file/file-1/status",
        json={"status": "translated"},
    )

    assert response.status_code == 200
    mock_project_manager.update_file_status_with_kanban_sync.assert_awaited_once_with(
        "proj-1",
        "file-1",
        "done",
    )


def test_update_project_config_delegates_source_path_to_manager(mock_project_manager):
    mock_project_manager.get_project.side_effect = [
        {
            "project_id": "proj-1",
            "source_path": "C:/Mods/Old",
            "game_id": "hoi4",
        },
        {
            "project_id": "proj-1",
            "source_path": "C:/Mods/New",
            "game_id": "hoi4",
        },
    ]

    client = TestClient(app)
    with patch("scripts.routers.projects.ProjectJsonManager") as mock_json_manager:
        mock_json_manager.return_value.get_config.return_value = {"translation_dirs": []}
        response = client.post(
            "/api/project/proj-1/config",
            json={"source_path": "C:/Mods/New", "translation_dirs": ["C:/Mods/New/out"]},
        )

    assert response.status_code == 200
    mock_project_manager.update_source_path.assert_awaited_once_with("proj-1", "C:/Mods/New")
    mock_json_manager.assert_called_with("C:/Mods/New")
    mock_json_manager.return_value.update_config.assert_called_once_with(
        {"translation_dirs": ["C:/Mods/New/out"]}
    )
    mock_project_manager.refresh_project_files.assert_awaited_once_with("proj-1")


def test_repair_project_metadata_delegates_to_manager(mock_project_manager):
    mock_project_manager.repair_project_metadata.return_value = {
        "status": "success",
        "actions": ["created_project_sidecar"],
        "warnings": [],
        "file_count": 2,
    }

    client = TestClient(app)
    response = client.post("/api/project/proj-1/repair-metadata")

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["file_count"] == 2
    mock_project_manager.repair_project_metadata.assert_awaited_once_with("proj-1")


def test_project_validation_status_prefers_translation_sidecar(mock_project_manager, tmp_path):
    source_root = tmp_path / "source" / "DemoMod"
    translation_root = tmp_path / "translation" / "en-DemoMod"
    source_root.mkdir(parents=True)
    translation_root.mkdir(parents=True)

    (source_root / ".remis_project.json").write_text(
        json.dumps({"config": {"translation_dirs": [str(translation_root)]}}),
        encoding="utf-8",
    )
    (source_root / ".remis_errors.json").write_text(
        json.dumps(
            {
                "issues": [
                    {
                        "file_name": "old.yml",
                        "key": "old.key",
                        "error_code": "old_source_issue",
                        "status": "detected",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    translation_sidecar = translation_root / ".remis_errors.json"
    translation_sidecar.write_text(
        json.dumps(
            {
                "issues": [
                    {
                        "file_name": "localization/english/demo_l_english.yml",
                        "key": "demo.one",
                        "target_lang": "en",
                        "error_code": "validation_residual_punctuation_found",
                        "status": "detected",
                    },
                    {
                        "file_name": "localization/english/demo_l_english.yml",
                        "key": "demo.two",
                        "target_lang": "en",
                        "error_code": "validation_vic3_color_tags_mismatch",
                        "status": "fixed",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    os.utime(source_root / ".remis_errors.json", (3000, 3000))
    os.utime(translation_sidecar, (2000, 2000))

    mock_project_manager.get_project.return_value = {
        "project_id": "proj-1",
        "source_path": str(source_root),
    }

    client = TestClient(app)
    response = client.get("/api/project/proj-1/validation-status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["issues_count"] == 1
    assert payload["sidecar_path"] == str(translation_sidecar)
    assert payload["issue_type_counts"] == {"validation_residual_punctuation_found": 1}
    assert payload["last_updated_at"].endswith("+00:00")
    assert {candidate["path"] for candidate in payload["sidecar_candidates"]} == {
        str(source_root / ".remis_errors.json"),
        str(translation_sidecar),
    }


def test_project_validation_status_can_select_source_sidecar(mock_project_manager, tmp_path):
    source_root = tmp_path / "source" / "DemoMod"
    translation_root = tmp_path / "translation" / "en-DemoMod"
    source_root.mkdir(parents=True)
    translation_root.mkdir(parents=True)

    (source_root / ".remis_project.json").write_text(
        json.dumps({"config": {"translation_dirs": [str(translation_root)]}}),
        encoding="utf-8",
    )
    source_sidecar = source_root / ".remis_errors.json"
    source_sidecar.write_text(
        json.dumps(
            {
                "issues": [
                    {
                        "file_name": "source.yml",
                        "key": "source.key",
                        "error_code": "source_issue",
                        "status": "detected",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    translation_sidecar = translation_root / ".remis_errors.json"
    translation_sidecar.write_text(
        json.dumps(
            {
                "issues": [
                    {
                        "file_name": "translated.yml",
                        "key": "translated.key",
                        "error_code": "translation_issue",
                        "status": "detected",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    mock_project_manager.get_project.return_value = {
        "project_id": "proj-1",
        "source_path": str(source_root),
    }

    client = TestClient(app)
    response = client.get(
        "/api/project/proj-1/validation-status",
        params={"sidecar_path": str(source_sidecar)},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["issues_count"] == 1
    assert payload["sidecar_path"] == str(source_sidecar)
    assert payload["issue_type_counts"] == {"source_issue": 1}


def test_project_validation_status_groups_selected_current_translation_version(mock_project_manager, tmp_path):
    source_root = tmp_path / "source" / "DemoMod"
    current_en = tmp_path / "translation" / "en-Demo-incremental-update-20260708"
    current_fr = tmp_path / "translation" / "fr-Demo-incremental-update-20260708"
    old_de = tmp_path / "translation" / "de-Demo-incremental-update-20260701"
    source_root.mkdir(parents=True)
    current_en.mkdir(parents=True)
    current_fr.mkdir(parents=True)
    old_de.mkdir(parents=True)

    (source_root / ".remis_project.json").write_text(
        json.dumps({"config": {"translation_dirs": [str(current_en), str(current_fr), str(old_de)]}}),
        encoding="utf-8",
    )
    selected_sidecar = current_en / "workshop_issues.json"
    selected_sidecar.write_text(
        json.dumps({
            "issues": [{
                "file_name": "en.yml",
                "key": "en.key",
                "error_code": "current_en_issue",
                "target_lang": "en",
                "status": "detected",
            }]
        }),
        encoding="utf-8",
    )
    (current_fr / "workshop_issues.json").write_text(
        json.dumps({
            "issues": [{
                "file_name": "fr.yml",
                "key": "fr.key",
                "error_code": "current_fr_issue",
                "target_lang": "fr",
                "status": "detected",
            }]
        }),
        encoding="utf-8",
    )
    (old_de / "workshop_issues.json").write_text(
        json.dumps({
            "issues": [{
                "file_name": "de.yml",
                "key": "de.key",
                "error_code": "old_de_issue",
                "target_lang": "de",
                "status": "detected",
            }]
        }),
        encoding="utf-8",
    )

    mock_project_manager.get_project.return_value = {
        "project_id": "proj-1",
        "source_path": str(source_root),
    }

    client = TestClient(app)
    response = client.get(
        "/api/project/proj-1/validation-status",
        params={"sidecar_path": str(selected_sidecar)},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["issues_count"] == 2
    assert payload["sidecar_scope"] == "current_translation_version"
    assert payload["issue_type_counts"] == {
        "current_en_issue": 1,
        "current_fr_issue": 1,
    }


def test_project_validation_status_keeps_folder_versions_separate_when_run_id_matches(mock_project_manager, tmp_path):
    source_root = tmp_path / "source" / "DemoMod"
    current_translation = tmp_path / "translation" / "Multilanguage-Demo-incremental-update-20260708"
    old_translation = tmp_path / "translation" / "Multilanguage-Demo-incremental-update-20260701"
    source_root.mkdir(parents=True)
    current_translation.mkdir(parents=True)
    old_translation.mkdir(parents=True)

    (source_root / ".remis_project.json").write_text(
        json.dumps({"config": {"translation_dirs": [str(old_translation), str(current_translation)]}}),
        encoding="utf-8",
    )
    selected_sidecar = current_translation / "workshop_issues.json"
    selected_sidecar.write_text(
        json.dumps({
            "project_id": "proj-1",
            "run_id": "same-run-from-bad-refresh",
            "issues": [{
                "file_name": "current.yml",
                "key": "current.key",
                "error_code": "current_issue",
                "target_lang": "de",
                "status": "detected",
            }]
        }),
        encoding="utf-8",
    )
    (old_translation / "workshop_issues.json").write_text(
        json.dumps({
            "project_id": "proj-1",
            "run_id": "same-run-from-bad-refresh",
            "issues": [{
                "file_name": "old.yml",
                "key": "old.key",
                "error_code": "old_issue",
                "target_lang": "de",
                "status": "detected",
            }]
        }),
        encoding="utf-8",
    )

    mock_project_manager.get_project.return_value = {
        "project_id": "proj-1",
        "source_path": str(source_root),
    }

    client = TestClient(app)
    response = client.get(
        "/api/project/proj-1/validation-status",
        params={"sidecar_path": str(selected_sidecar)},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["issues_count"] == 1
    assert payload["issue_type_counts"] == {"current_issue": 1}


def test_project_validation_status_defaults_to_latest_folder_version(mock_project_manager, tmp_path):
    source_root = tmp_path / "source" / "DemoMod"
    current_translation = tmp_path / "translation" / "Multilanguage-Demo-incremental-update-20260708"
    old_translation = tmp_path / "translation" / "Multilanguage-Demo-incremental-update-20260701"
    source_root.mkdir(parents=True)
    current_translation.mkdir(parents=True)
    old_translation.mkdir(parents=True)

    (source_root / ".remis_project.json").write_text(
        json.dumps({"config": {"translation_dirs": [str(old_translation), str(current_translation)]}}),
        encoding="utf-8",
    )
    (old_translation / "workshop_issues.json").write_text(
        json.dumps({
            "issues": [{
                "file_name": "old.yml",
                "key": "old.key",
                "error_code": "old_issue",
                "target_lang": "de",
                "status": "detected",
            }]
        }),
        encoding="utf-8",
    )
    current_sidecar = current_translation / "workshop_issues.json"
    current_sidecar.write_text(
        json.dumps({
            "issues": [{
                "file_name": "current.yml",
                "key": "current.key",
                "error_code": "current_issue",
                "target_lang": "de",
                "status": "detected",
            }]
        }),
        encoding="utf-8",
    )

    mock_project_manager.get_project.return_value = {
        "project_id": "proj-1",
        "source_path": str(source_root),
    }

    client = TestClient(app)
    response = client.get("/api/project/proj-1/validation-status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["sidecar_path"] == str(current_sidecar)
    assert payload["issue_type_counts"] == {"current_issue": 1}


def test_project_validation_status_keeps_distinct_details_for_same_key(mock_project_manager, tmp_path):
    source_root = tmp_path / "source" / "DemoMod"
    translation_root = tmp_path / "translation" / "Multilanguage-Demo-incremental-update-20260708"
    source_root.mkdir(parents=True)
    translation_root.mkdir(parents=True)

    (source_root / ".remis_project.json").write_text(
        json.dumps({"config": {"translation_dirs": [str(translation_root)]}}),
        encoding="utf-8",
    )
    (translation_root / "workshop_issues.json").write_text(
        json.dumps({
            "issues": [
                {
                    "file_name": "current.yml",
                    "key": "same.key",
                    "error_code": "variable_mismatch",
                    "details": "variable A missing",
                    "target_lang": "de",
                    "status": "detected",
                },
                {
                    "file_name": "current.yml",
                    "key": "same.key",
                    "error_code": "variable_mismatch",
                    "details": "variable B missing",
                    "target_lang": "de",
                    "status": "detected",
                },
            ]
        }),
        encoding="utf-8",
    )

    mock_project_manager.get_project.return_value = {
        "project_id": "proj-1",
        "source_path": str(source_root),
    }

    client = TestClient(app)
    response = client.get("/api/project/proj-1/validation-status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["issues_count"] == 2
    assert payload["issue_type_counts"] == {"variable_mismatch": 2}


def test_project_validation_status_groups_explicit_run_metadata(mock_project_manager, tmp_path):
    source_root = tmp_path / "source" / "DemoMod"
    current_en = tmp_path / "translation" / "english-output"
    current_fr = tmp_path / "translation" / "french-output"
    old_de = tmp_path / "translation" / "german-output"
    source_root.mkdir(parents=True)
    current_en.mkdir(parents=True)
    current_fr.mkdir(parents=True)
    old_de.mkdir(parents=True)

    (source_root / ".remis_project.json").write_text(
        json.dumps({"config": {"translation_dirs": [str(current_en), str(current_fr), str(old_de)]}}),
        encoding="utf-8",
    )
    selected_sidecar = current_en / "workshop_issues.json"
    selected_sidecar.write_text(
        json.dumps({
            "project_id": "proj-1",
            "run_id": "run-current",
            "source_version_id": 7,
            "issues": [{
                "file_name": "en.yml",
                "key": "en.key",
                "error_code": "current_en_issue",
                "target_lang": "en",
                "status": "detected",
            }]
        }),
        encoding="utf-8",
    )
    (current_fr / "workshop_issues.json").write_text(
        json.dumps({
            "project_id": "proj-1",
            "run_id": "run-current",
            "source_version_id": 7,
            "issues": [{
                "file_name": "fr.yml",
                "key": "fr.key",
                "error_code": "current_fr_issue",
                "target_lang": "fr",
                "status": "detected",
            }]
        }),
        encoding="utf-8",
    )
    (old_de / "workshop_issues.json").write_text(
        json.dumps({
            "project_id": "proj-1",
            "run_id": "run-old",
            "source_version_id": 3,
            "issues": [{
                "file_name": "de.yml",
                "key": "de.key",
                "error_code": "old_de_issue",
                "target_lang": "de",
                "status": "detected",
            }]
        }),
        encoding="utf-8",
    )

    mock_project_manager.get_project.return_value = {
        "project_id": "proj-1",
        "source_path": str(source_root),
    }

    client = TestClient(app)
    response = client.get(
        "/api/project/proj-1/validation-status",
        params={"sidecar_path": str(selected_sidecar)},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["issues_count"] == 2
    assert payload["issue_type_counts"] == {
        "current_en_issue": 1,
        "current_fr_issue": 1,
    }


def test_project_validation_status_rejects_unknown_sidecar(mock_project_manager, tmp_path):
    source_root = tmp_path / "source" / "DemoMod"
    source_root.mkdir(parents=True)
    (source_root / ".remis_errors.json").write_text(
        json.dumps({"issues": []}),
        encoding="utf-8",
    )
    mock_project_manager.get_project.return_value = {
        "project_id": "proj-1",
        "source_path": str(source_root),
    }

    client = TestClient(app)
    response = client.get(
        "/api/project/proj-1/validation-status",
        params={"sidecar_path": str(tmp_path / "outside.json")},
    )

    assert response.status_code == 400
