"""Exercise both provider entries against an OpenAI-compatible loopback stub."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from fastapi.testclient import TestClient

from scripts.core.api_handler import get_handler
from scripts.core.copilot import provider_readiness
from scripts.web_server import app


@pytest.fixture
def local_engine():
    class Engine(BaseHTTPRequestHandler):
        model_id = "pack-specific-model-alias"

        def log_message(self, *_args):
            pass

        def reply(self, status, payload):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def authorized(self):
            expected = self.server.expected_key
            if not expected or self.headers.get("Authorization") == f"Bearer {expected}":
                return True
            self.reply(401, {"error": "unauthorized"})
            return False

        def do_GET(self):
            if self.path != "/v1/models":
                self.reply(404, {})
            elif self.authorized():
                self.reply(200, {"data": [{"id": self.model_id}]})

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                self.reply(404, {})
                return
            if not self.authorized():
                return
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.completion_request = payload
            self.reply(200, {
                "model": self.model_id,
                "choices": [{"message": {"role": "assistant", "content": "Port $NAME$ [Country.GetName]"}}],
            })

    with ThreadingHTTPServer(("127.0.0.1", 0), Engine) as server:
        server.expected_key = None
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server, f"http://127.0.0.1:{server.server_port}/v1", Engine.model_id
        finally:
            server.shutdown()
            thread.join()


@pytest.mark.asyncio
@pytest.mark.parametrize(("provider_id", "key"), [("strata", "synthetic-local-key"), ("basalt", None)])
async def test_discovery_readiness_and_translation_use_server_model(
    provider_id, key, local_engine, monkeypatch,
):
    server, base_url, model_id = local_engine
    server.expected_key = key
    overrides = {provider_id: {"api_url": base_url, "selected_model": model_id}}
    monkeypatch.setattr("scripts.app_settings.config_manager.get_value", lambda *_args: overrides)
    monkeypatch.setattr("scripts.routers.config.get_api_key", lambda *_args: None)
    monkeypatch.setattr("scripts.core.local_handler.get_api_key", lambda *_args: key)
    monkeypatch.setattr(provider_readiness, "get_api_key", lambda *_args: key)

    client = TestClient(app)
    try:
        request = {"provider_id": provider_id, "api_url": base_url}
        if key:
            failed = client.post("/api/providers/test-connection", json=request)
            assert failed.status_code == 502
            request["api_key"] = key
        discovered = client.post("/api/providers/test-connection", json=request)
        assert discovered.status_code == 200
        assert discovered.json()["models"] == [model_id]
        assert "api_key" not in discovered.json()
    finally:
        client.close()

    readiness = await provider_readiness.check_provider_readiness(provider_id, model_id)
    assert readiness["ready"] and readiness["checks"]["local"]
    assert not readiness["checks"]["credential_required"]

    handler = get_handler(provider_id)
    source = "Harbor $NAME$ [Country.GetName]"
    with handler.client:
        translated = handler.generate_with_messages([{"role": "user", "content": source}])
    assert translated == "Port $NAME$ [Country.GetName]"
    assert server.completion_request["model"] == model_id
    assert server.completion_request["messages"][0]["content"] == source


def test_discovery_does_not_read_saved_key_for_another_server(local_engine, monkeypatch):
    server, base_url, model_id = local_engine
    saved_key = "synthetic-saved-key"
    key_lookups = []
    monkeypatch.setattr(
        "scripts.app_settings.config_manager.get_value",
        lambda *_args: {"strata": {"api_url": "http://127.0.0.1:8888/v1"}},
    )
    def get_saved_key(*args):
        key_lookups.append(args)
        return saved_key
    monkeypatch.setattr("scripts.routers.config.get_api_key", get_saved_key)

    with TestClient(app) as client:
        payload = {"provider_id": "strata", "api_url": base_url}
        discovered = client.post("/api/providers/test-connection", json=payload)
        assert discovered.status_code == 200
        assert discovered.json()["models"] == [model_id]
        assert key_lookups == []

        server.expected_key = saved_key
        monkeypatch.setattr(
            "scripts.app_settings.config_manager.get_value",
            lambda *_args: {"strata": {"api_url": base_url}},
        )
        discovered = client.post("/api/providers/test-connection", json=payload)
        assert discovered.status_code == 200
        assert key_lookups == [("strata", "STRATA_API_KEY")]
