import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    monkeypatch.setenv("JWT_SECRET", "test-secret")
    monkeypatch.setenv("LIVEKIT_URL", "wss://example.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "APIkey123")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "secret456")
    from app.core.config import get_settings
    get_settings.cache_clear()
    from app.main import create_app
    return TestClient(create_app())


def test_voice_token_mints_jwt(client):
    r = client.post("/api/v1/voice/token", json={"room_name": "room1", "participant_name": "alice"})
    assert r.status_code == 200
    data = r.json()
    assert data["url"] == "wss://example.livekit.cloud"
    assert isinstance(data["token"], str) and len(data["token"]) > 20


def test_voice_token_missing_config(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    monkeypatch.setenv("JWT_SECRET", "test-secret")
    from app.core.config import get_settings
    get_settings.cache_clear()
    from app.main import create_app
    c = TestClient(create_app())
    r = c.post("/api/v1/voice/token", json={"room_name": "room1", "participant_name": "alice"})
    assert r.status_code == 503
