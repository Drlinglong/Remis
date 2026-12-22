from fastapi.testclient import TestClient

from scripts.web_server import app


def _response_schema(paths, path, method, status):
    return paths[path][method]["responses"][status]["content"][
        "application/json"
    ]["schema"]


def test_high_risk_router_response_contracts_are_published():
    schema = app.openapi()
    paths = schema["paths"]

    assert _response_schema(
        paths, "/api/translate/start", "post", "200"
    )["$ref"].endswith("/TranslationTaskResponse")
    assert _response_schema(
        paths, "/api/translate_v2", "post", "200"
    )["$ref"].endswith("/TranslationTaskResponse")
    assert _response_schema(
        paths, "/api/model-arena/runs", "post", "201"
    )["$ref"].endswith("/ModelArenaRunResponse")
    assert _response_schema(
        paths, "/api/model-arena/runs/{run_id}", "get", "200"
    )["$ref"].endswith("/ModelArenaRunResponse")
    assert _response_schema(
        paths, "/api/system/stats", "get", "200"
    )["$ref"].endswith("/SystemStatsResponse")
    assert _response_schema(
        paths, "/api/system/reset-db", "post", "200"
    )["$ref"].endswith("/SystemActionResponse")
    assert _response_schema(
        paths, "/api/system/reset-project-db", "post", "200"
    )["$ref"].endswith("/SystemActionResponse")
    assert _response_schema(
        paths, "/api/system/reset-demo-state", "post", "200"
    )["$ref"].endswith("/DemoResetResponse")
    assert _response_schema(
        paths, "/api/tools/generate_workshop_description", "post", "200"
    )["$ref"].endswith("/WorkshopDescriptionResponse")


def test_zip_upload_is_marked_as_legacy_while_project_translation_is_current():
    paths = app.openapi()["paths"]

    assert paths["/api/translate"]["post"]["deprecated"] is True
    assert paths["/api/translate"]["post"]["summary"] == "Legacy ZIP upload translation"
    assert "not part of the current product flow" in paths["/api/translate"]["post"]["description"]
    assert paths["/api/translate/start"]["post"].get("deprecated") is not True


def test_retired_zip_upload_redirects_users_to_local_projects_before_unpacking():
    response = TestClient(app).post(
        "/api/translate",
        files={"file": ("demo.zip", b"not a zip", "application/zip")},
        data={
            "game_profile_id": "victoria3",
            "source_lang_code": "en",
            "target_lang_codes": "zh-CN",
            "api_provider": "gemini",
        },
    )
    assert response.status_code == 410
    assert "local folder" in response.json()["detail"]
