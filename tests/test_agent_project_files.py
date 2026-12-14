from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from scripts.shared.services import project_manager
from scripts.web_server import app
from scripts.core.services.game_support_service import get_game_support


def test_agent_discovers_file_ids_and_completion_without_mutation(monkeypatch):
    rows = [{"file_id": "translation-id", "project_id": "p", "file_type": "translation", "status": "done"}]
    monkeypatch.setattr(project_manager, "get_project", AsyncMock(return_value={"project_id": "p"}))
    scan = AsyncMock(return_value=rows)
    monkeypatch.setattr(project_manager, "get_project_files", scan)
    result = TestClient(app).get("/api/agent/projects/p/files")
    assert result.status_code == 200
    assert result.json()["files"] == rows
    assert result.json()["read_only"] is True
    scan.assert_awaited_once_with("p")


def test_unknown_project_does_not_scan_arbitrary_paths(monkeypatch):
    monkeypatch.setattr(project_manager, "get_project", AsyncMock(return_value=None))
    scan = AsyncMock()
    monkeypatch.setattr(project_manager, "get_project_files", scan)
    assert TestClient(app).get("/api/agent/projects/missing/files").status_code == 404
    scan.assert_not_awaited()


def test_probably_stolen_distinguishes_export_from_approved_local_update():
    support = get_game_support("probably_stolen")
    assert support["native_overlay_export"]["deployment_supported"] is False
    assert support["local_install"]["update_field"] == "replace_existing"
    assert support["local_install"]["retains_update_backup"]
    assert support["native_overlay_export"]["binding_refresh_requires_identical_sources"]
    assert support["runtime_verified"] is False
