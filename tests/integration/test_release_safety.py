"""Phase 13: release safety checks on an application started with the PRODUCTION configuration.

Each control was introduced and tested in its own phase; this file checks them together, in the configuration a
deployment uses, so a regression in how they are combined is caught. Synthetic users only.
"""
from __future__ import annotations

import pytest

from preventvital.config import ConfigError, load_config
from tests.assurance.helpers import pass_all_gates
from tests.foundation.conftest import Api
from tests.production import production_app, set_env

SCORE, RISKS, PROGRAMS = "/api/v1/vital-score", "/api/v1/risks", "/api/v1/programs"


@pytest.fixture()
def prod(monkeypatch, tmp_path):
    set_env(monkeypatch)
    monkeypatch.setenv("PREVENTVITAL_LAB_STORAGE_DIR", str(tmp_path / "files"))
    monkeypatch.setenv("PREVENTVITAL_LAB_PHOTO_UPLOADS", "1")          # asked for: production still refuses
    monkeypatch.setenv("PREVENTVITAL_KNOWLEDGE_ALLOW_UNREVIEWED", "1")  # asked for: production still refuses
    monkeypatch.setenv("PREVENTVITAL_EMERGENCY_MODEL_DIR", str(tmp_path / "no-model"))
    return production_app(tmp_path / "prod.db")


def https(app) -> Api:
    client = Api(app)
    client.client.environ_base["HTTP_X_FORWARDED_PROTO"] = "https"
    return client


def test_production_forces_safe_settings(prod):
    cfg = prod.extensions["preventvital"].cfg
    assert cfg["LAB_PHOTO_UPLOADS"] is False                 # photo extraction stays off
    assert cfg["KNOWLEDGE_ALLOW_UNREVIEWED"] is False         # unreviewed sources never reach answers
    assert cfg.get("VITA_LLM_MODE", "off") == "off"           # no generative model
    assert cfg["ILLUSTRATION_POLICY"] == "off"                # unreviewed illustrations not served
    assert cfg["ACCESS_LOG"] is True


@pytest.mark.parametrize("var,value", [
    ("PREVENTVITAL_VITA_LLM_MODE", "research"),
    ("PREVENTVITAL_LLM_PROVIDER", "local"),
    ("PREVENTVITAL_LLM_PROVIDER", "hosted"),
    ("PREVENTVITAL_LLM_PROVIDER", "ollama"),
    ("MEDIBOT_USE_OLLAMA", "1"),
    ("PREVENTVITAL_KNOWLEDGE_VECTOR_STORE", "chroma-http"),
    ("PREVENTVITAL_LAB_STORAGE_DIR", "relative/lab_files"),
])
def test_production_refuses_unapproved_or_unsafe_configuration(monkeypatch, var, value):
    set_env(monkeypatch, PREVENTVITAL_DATABASE_URL="postgresql://u@h/db")
    load_config("production")                       # accepted without the one unsafe setting
    monkeypatch.setenv(var, value)
    with pytest.raises(ConfigError, match=var):
        load_config("production")


def test_illustration_policy_values_are_validated(monkeypatch):
    monkeypatch.setenv("PREVENTVITAL_ILLUSTRATION_POLICY", "approved")      # no such policy can be self-declared
    with pytest.raises(ConfigError):
        load_config("testing")


def test_unreviewed_illustrations_are_not_served_in_production(prod):
    c = https(prod)
    for path in ("illustrations/heart.webp", "css/../illustrations/heart.webp", "css/%2e%2e/illustrations/heart.webp"):
        assert c.get("/static/" + path).status_code == 404, path      # until SEP-3 the second one was served
    page = c.get("/labs").get_data(as_text=True)
    assert 'data-illustrations="off"' in page


def test_unreviewed_illustrations_are_labelled_research_material_elsewhere(make_app):
    app = make_app()
    c = Api(app)
    assert c.get("/static/illustrations/heart.webp").status_code == 200
    assert 'data-illustrations="research_labelled"' in c.get("/labs").get_data(as_text=True)


def test_unreviewed_interface_translations_are_off_in_production(prod, make_app, monkeypatch):
    assert 'data-ui-languages="en"' in https(prod).get("/labs").get_data(as_text=True)
    assert 'data-ui-languages="en,hi,te"' in Api(make_app()).get("/labs").get_data(as_text=True)
    monkeypatch.setenv("PREVENTVITAL_UI_TRANSLATION_POLICY", "reviewed")   # no such policy can be self-declared
    with pytest.raises(ConfigError):
        load_config("testing")


def test_readiness_and_emergency_first_in_production(prod):
    c = https(prod)
    r = c.get("/api/ready")   # AUD-00-007: without the emergency model the instance gets no traffic
    assert r.status_code == 503
    assert r.get_json()["checks"]["emergency_recognition"]["code"] == "emergency_model_unavailable"

    class Layer:
        def ready(self):
            return True

        def __call__(self, text):
            return 0.0
    prod.extensions["medibot"].semantic_emergency = Layer()
    r = c.get("/api/ready")
    assert r.status_code == 200 and r.get_json()["status"] == "ready"
    chat = c.client.post("/api/chat", json={"message": "I have crushing chest pain"})
    resp = chat.get_json()["response"]
    assert chat.status_code == 200 and resp["type"] == "emergency" and "112" in resp["text"]


def test_unapproved_clinical_configurations_stay_unavailable_in_production(prod):
    from preventvital.score import service as score_service
    c = https(prod)
    c.register("prod.patient@example.test")
    for p in ("health_data_storage", "lab_report_processing", "health_tracking"):
        assert c.grant(p).status_code == 201
    for path in (f"{SCORE}/readiness", RISKS, PROGRAMS):
        assert c.get(path).get_json()["code"] == "capability_not_released"
    for cap in ("vital_score", "health_risk_rules", "preventive_program_matching"):     # SYNTHETIC: and behind the outer lock
        pass_all_gates(prod, cap)
    assert c.get(f"{SCORE}/readiness").get_json()["status"] == "scoring_configuration_unavailable"
    risk = c.get(RISKS).get_json()
    assert risk["status"] == "clinical_configuration_unavailable"
    assert c.get(PROGRAMS).get_json()["status"] == "configuration_unavailable"
    ext = prod.extensions["preventvital"]
    with ext.db.session_factory() as s, pytest.raises(Exception) as err:
        score_service.demo_activate(s, ext.cfg, "synthetic-demo-vital-score", 1)
    assert getattr(err.value, "code", "") == "demo_forbidden_in_production"


def test_photo_upload_is_refused_in_production(prod):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import lab_samples
    from tests.labs.conftest import upload
    c = https(prod)
    c.register("prod.photo@example.test")
    c.grant("health_data_storage")
    c.grant("lab_report_processing")
    data, _ = lab_samples.sample("report_image_jpeg")
    assert upload(c, data, "photo.jpg").get_json()["code"] == "capability_not_released"
    pass_all_gates(prod, "lab_report_extraction")               # SYNTHETIC: and behind the outer lock
    r = upload(c, data, "photo.jpg")
    assert r.status_code == 415 and r.get_json()["code"] == "photo_not_supported"
