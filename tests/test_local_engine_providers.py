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


@pytest.mark.parametrize("provider_id", ["strata", "basalt"])
def test_agent_and_app_share_discovered_reasoning_and_wire_request(provider_id, local_engine, monkeypatch):
    server, base_url, _ = local_engine
    server.RequestHandlerClass.model_id = "pack/Qwen4-35B-A3B-Q4"
    model_id = server.RequestHandlerClass.model_id
    saved = {}
    monkeypatch.setattr("scripts.app_settings.config_manager.get_value", lambda *_args: saved)

    def save_value(_key, value):
        saved.clear()
        saved.update(value)

    monkeypatch.setattr("scripts.app_settings.config_manager.set_value", save_value)
    monkeypatch.setattr("scripts.routers.config.get_api_key", lambda *_args: None)
    monkeypatch.setattr("scripts.core.local_handler.get_api_key", lambda *_args: None)
    with TestClient(app) as client:
        capabilities = client.get("/api/agent/capabilities").json()["local_inference"]
        assert provider_id in capabilities["providers"]
        probe = client.post(capabilities["discover_models"]["path"], json={
            "provider_id": provider_id, "api_url": base_url,
        })
        assert probe.status_code == 200
        presets = probe.json()["reasoning_models"][model_id]["presets"]
        assert list(presets) == ["none", "low", "high", "xhigh"]
        config = {
            "provider_id": provider_id, "api_url": base_url,
            "models": [model_id], "selected_model": model_id,
            "reasoning_builtin_enabled": True, "reasoning_preset": "xhigh",
        }
        update = client.post(capabilities["save_settings"]["path"], json=config)
        assert update.status_code == 200
        settings = client.get(capabilities["settings"]["path"].format(provider_id=provider_id)).json()
        assert settings["selected_model"] == model_id
        assert settings["reasoning"]["mapping_preview"] == {"reasoning_effort": "xhigh"}
        assert "api_key" not in settings and "masked_key" not in settings
        config["reasoning_preset"] = "medium"
        assert client.post(capabilities["save_settings"]["path"], json=config).status_code == 400

    handler = get_handler(provider_id)
    with handler.client:
        assert handler.generate_with_messages([{"role": "user", "content": "Harbor"}])
    assert server.completion_request["reasoning_effort"] == "xhigh"
    saved[provider_id]["reasoning_preset"] = "none"
    handler = get_handler(provider_id)
    with handler.client:
        assert handler.generate_with_messages([{"role": "user", "content": "Harbor"}])
    assert server.completion_request["reasoning_effort"] == "none"

    alternate = "pack/Qwen3.8-Flash-Next-test"
    handler = get_handler(provider_id, model_name=alternate)
    with handler.client:
        assert handler.generate_with_messages([{"role": "user", "content": "Harbor"}])
    assert server.completion_request["model"] == alternate
    assert "reasoning_effort" not in server.completion_request

    saved[provider_id]["reasoning_builtin_enabled"] = False
    handler = get_handler(provider_id)
    with handler.client:
        assert handler.generate_with_messages([{"role": "user", "content": "Harbor"}])
    assert "reasoning_effort" not in server.completion_request


def test_local_reasoning_does_not_guess_unidentified_alias_or_mix_qwen_families():
    from scripts.core.local_reasoning import local_reasoning_capability

    for engine in ("strata", "basalt"):
        assert local_reasoning_capability(engine, "my-personal-alias") is None
        flash = local_reasoning_capability(engine, "Qwen/Qwen3.8-Flash-Next-Q4")
        assert list(flash["presets"]) == ["low", "medium", "xhigh"]
        assert flash["default_preset"] == "xhigh"
