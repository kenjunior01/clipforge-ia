import json

import ai as ai_service
from ai import ai_gateway
from helpers import register_and_login


class _FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


def _model_payload(content):
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}


SCRIPT_JSON = json.dumps(
    {
        "title": "Poupar energia em casa",
        "hook": "Sabia que gasta mais energia em standby do que a lavar a roupa?",
        "scenes": [
            "Desligue os aparelhos da tomada.",
            "Troque as lâmpadas por LED.",
            "Programe o ar condicionado.",
            "Conte quanto poupou no fim do mês.",
        ],
        "script": "Sabia que gasta mais energia em standby do que a lavar a roupa? Desligue os aparelhos da tomada...",
        "hashtags": ["#energia", "#poupar", "casa"],
    }
)


def test_ai_status_reports_configured_gateway(client):
    status = client.get("/ai/status")
    assert status.status_code == 200
    data = status.json()
    assert data["configured"] is True
    assert data["model"] == "openai/gpt-4o-mini"
    assert data["provider"] == "vercel-ai-gateway"


def test_generate_script_requires_auth(client):
    resp = client.post("/ai/script", json={"subject": "Poupar energia em casa"})
    assert resp.status_code == 401


def test_generate_script_calls_ai_gateway_and_normalizes_response(client, monkeypatch):
    headers = register_and_login(client)
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None, **kwargs):
        captured.update(
            {"url": url, "headers": headers, "body": json, "timeout": timeout}
        )
        return _FakeResponse(200, _model_payload(SCRIPT_JSON))

    monkeypatch.setattr(ai_service.requests, "post", fake_post)

    resp = client.post(
        "/ai/script",
        json={"subject": "Poupar energia em casa", "aspect_ratio": "9:16"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["subject"] == "Poupar energia em casa"
    assert data["title"] == "Poupar energia em casa"
    assert len(data["scenes"]) == 4
    assert data["script"].startswith("Sabia que gasta")
    assert data["hashtags"] == ["#energia", "#poupar", "#casa"]
    assert data["model"] == "openai/gpt-4o-mini"

    assert captured["url"] == "https://ai-gateway.test/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer test-ai-gateway-key"
    assert captured["body"]["model"] == "openai/gpt-4o-mini"
    assert captured["body"]["response_format"] == {"type": "json_object"}
    user_prompt = captured["body"]["messages"][1]["content"]
    assert "Poupar energia em casa" in user_prompt
    assert "9:16" not in user_prompt
    assert "vertical" in user_prompt

    # Não consome créditos nem cria tarefas
    assert client.get("/credits/balance", headers=headers).json()["balance"] == 10
    assert client.get("/users/me/videos", headers=headers).json() == []


def test_generate_script_upstream_error_returns_502(client, monkeypatch):
    headers = register_and_login(client)

    def fake_post(*args, **kwargs):
        return _FakeResponse(429, {"error": {"message": "Rate limit atingido"}})

    monkeypatch.setattr(ai_service.requests, "post", fake_post)
    resp = client.post(
        "/ai/script", json={"subject": "Poupar energia em casa"}, headers=headers
    )
    assert resp.status_code == 502
    assert "Rate limit atingido" in resp.json()["detail"]


def test_generate_script_invalid_model_output_returns_502(client, monkeypatch):
    headers = register_and_login(client)
    monkeypatch.setattr(
        ai_gateway, "_chat", lambda *args, **kwargs: "isto não é json"
    )
    resp = client.post(
        "/ai/script", json={"subject": "Poupar energia em casa"}, headers=headers
    )
    assert resp.status_code == 502


def test_generate_script_unconfigured_returns_503(client, monkeypatch):
    headers = register_and_login(client)
    monkeypatch.setattr(ai_gateway, "_token", lambda *args, **kwargs: "")
    assert client.get("/ai/status").json()["configured"] is False
    resp = client.post(
        "/ai/script", json={"subject": "Poupar energia em casa"}, headers=headers
    )
    assert resp.status_code == 503


def test_generate_script_validates_subject(client):
    headers = register_and_login(client)
    short = client.post("/ai/script", json={"subject": "ab"}, headers=headers)
    assert short.status_code == 422
    padded = client.post(
        "/ai/script", json={"subject": "a" * 301}, headers=headers
    )
    assert padded.status_code == 422


def test_generate_script_uses_nvidia_when_gateway_unconfigured(client, monkeypatch):
    headers = register_and_login(client)
    monkeypatch.setattr(ai_gateway, "_token", lambda *args, **kwargs: "")
    monkeypatch.setattr(ai_service.settings, "NVIDIA_API_KEY", "test-nvidia-key")
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None, **kwargs):
        captured.update({"url": url, "headers": headers, "body": json})
        return _FakeResponse(200, _model_payload(SCRIPT_JSON))

    monkeypatch.setattr(ai_service.requests, "post", fake_post)

    status = client.get("/ai/status").json()
    assert status["configured"] is True
    assert status["provider"] == "nvidia"

    resp = client.post(
        "/ai/script", json={"subject": "Poupar energia em casa"}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["model"] == "qwen/qwen4-35b-a3b"
    assert captured["url"] == "https://integrate.api.nvidia.com/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer test-nvidia-key"
    assert captured["body"]["model"] == "qwen/qwen4-35b-a3b"


def test_generate_script_falls_back_to_nvidia_when_gateway_fails(client, monkeypatch):
    headers = register_and_login(client)
    monkeypatch.setattr(ai_service.settings, "NVIDIA_API_KEY", "test-nvidia-key")
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None, **kwargs):
        calls.append(url)
        if "ai-gateway.test" in url:
            return _FakeResponse(429, {"error": {"message": "Rate limit atingido"}})
        return _FakeResponse(200, _model_payload(SCRIPT_JSON))

    monkeypatch.setattr(ai_service.requests, "post", fake_post)
    resp = client.post(
        "/ai/script", json={"subject": "Poupar energia em casa"}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert len(calls) == 2
    assert calls[0].startswith("https://ai-gateway.test")
    assert calls[1].startswith("https://integrate.api.nvidia.com")
