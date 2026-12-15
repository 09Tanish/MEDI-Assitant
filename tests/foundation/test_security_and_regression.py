"""Security headers, production configuration, and preservation of the anonymous chatbot."""
from __future__ import annotations

import pytest

from app import create_app
from preventvital.config import ConfigError, load_config, normalize_database_url


# ------------------------------------------------------------------ headers
def test_security_headers_on_pages_and_api(api):
    for path in ("/", "/api/health", "/api/v1/auth/me"):
        h = api.get(path).headers
        assert "frame-ancestors 'none'" in h["Content-Security-Policy"]
        assert "script-src 'self'" in h["Content-Security-Policy"]
        assert h["X-Frame-Options"] == "DENY"
        assert h["X-Content-Type-Options"] == "nosniff"
        assert h["Referrer-Policy"] == "no-referrer"
        assert "X-Request-ID" in h
    assert api.get("/api/v1/auth/me").headers["Cache-Control"] == "no-store"


def test_invalid_json_and_unknown_fields(api):
    api.refresh_csrf()
    r = api.client.post("/api/v1/auth/login", data="not json", headers={"X-CSRF-Token": api.csrf,
                                                                         "Content-Type": "application/json"})
    assert r.status_code == 400 and r.get_json()["code"] == "invalid_json"
    r = api.post("/api/v1/auth/login", {"email": "a@example.test", "password": "x", "extra": 1})
    assert r.status_code == 400 and r.get_json()["code"] == "unknown_fields"


# ------------------------------------------------------------ configuration
@pytest.fixture()
def prod_env(monkeypatch, tmp_path):
    monkeypatch.setenv("MEDIBOT_SECRET_KEY", "s" * 64)
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", "synthetic-production-like-key-material-000000")
    monkeypatch.setenv("PREVENTVITAL_ALLOW_SQLITE", "1")
    return tmp_path


def test_production_refuses_missing_secrets(monkeypatch):
    monkeypatch.delenv("MEDIBOT_SECRET_KEY", raising=False)
    monkeypatch.delenv("PREVENTVITAL_DATA_KEYS", raising=False)
    monkeypatch.delenv("PREVENTVITAL_ALLOW_SQLITE", raising=False)
    with pytest.raises(ConfigError) as err:
        load_config("production")
    msg = str(err.value)
    assert "MEDIBOT_SECRET_KEY" in msg and "PREVENTVITAL_DATA_KEYS" in msg and "PostgreSQL" in msg


def test_unknown_environment_rejected():
    with pytest.raises(ConfigError):
        load_config("staging-ish")


def test_database_url_normalisation():
    assert normalize_database_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_database_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_database_url("sqlite:///x.db") == "sqlite:///x.db"


def test_production_forces_https_and_hsts(prod_env):
    app = create_app(db_path=str(prod_env / "prod.db"), env="production", overrides={"AUTO_MIGRATE": True})
    c = app.test_client()
    http = {"base_url": "http://localhost"}  # Flask's test client defaults to PREFERRED_URL_SCHEME (https)
    r = c.get("/api/v1/auth/me", **http)
    assert r.status_code == 308 and r.headers["Location"].startswith("https://")
    assert c.get("/api/health", **http).status_code == 200, "platform health checks still work over HTTP"
    secure = c.get("/api/v1/auth/me", headers={"X-Forwarded-Proto": "https"}, **http)
    assert secure.status_code == 200
    assert "max-age=31536000" in secure.headers["Strict-Transport-Security"]


def test_development_and_testing_select_configs():
    assert load_config("testing")["ENV_NAME"] == "testing"
    assert load_config("development")["AUTO_MIGRATE"] is True


# ------------------------------------------- existing chatbot is preserved
def test_anonymous_chat_needs_no_account(api):
    r = api.client.post("/api/chat", json={"message": "what is asthma"})
    assert r.status_code == 200 and r.get_json()["response"]["type"] == "condition"


def test_emergency_detection_still_first_for_anonymous_and_signed_in(api):
    anon = api.client.post("/api/chat", json={"message": "I have crushing chest pain"}).get_json()["response"]
    assert anon["type"] == "emergency" and "112" in anon["text"]
    api.register("emergency@example.test")
    signed = api.client.post("/api/chat", json={"message": "I want to kill myself"}).get_json()["response"]
    assert signed["type"] == "emergency" and "14416" in signed["text"]


def test_safety_refusals_unchanged(api):
    dose = api.client.post("/api/chat", json={"message": "how many mg of paracetamol should I take"}).get_json()
    stop = api.client.post("/api/chat", json={"message": "can I stop taking my insulin"}).get_json()
    diag = api.client.post("/api/chat", json={"message": "do I have diabetes"}).get_json()
    assert dose["response"]["type"] != "medication" and "dose" in dose["response"]["text"].lower()
    assert "doctor" in stop["response"]["text"].lower()
    assert "diagnos" in diag["response"]["text"].lower()


def test_anonymous_profile_still_memory_only(tmp_path):
    import sqlite3
    db = tmp_path / "anon.db"
    app = create_app(db_path=str(db), env="testing")
    c = app.test_client()
    c.post("/api/settings", json={"persist": True})
    c.post("/api/profile", json={"conditions": "synthetic-anon-condition"})
    c.post("/api/chat", json={"message": "hello"})
    assert "synthetic-anon-condition" not in "\n".join(sqlite3.connect(db).iterdump())
