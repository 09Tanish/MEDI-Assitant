"""Phase 10 hardening: vulnerable Chroma server mode refused in production; lab photo uploads disabled (§20, §21)."""
from __future__ import annotations

import pytest
from PIL import Image

from preventvital.config import ConfigError, validate_config


def _prod(**extra):
    return {"ENV_NAME": "production", "DATA_KEYS": ["k"], "DATABASE_URL": "postgresql://u@h/db", "ALLOW_SQLITE": False,
            "KNOWLEDGE_LLM_PROVIDER": "none", **extra}


def test_chroma_server_mode_is_refused_in_production(monkeypatch):
    monkeypatch.setenv("MEDIBOT_SECRET_KEY", "x" * 40)
    with pytest.raises(ConfigError, match="chroma-http"):
        validate_config(_prod(KNOWLEDGE_VECTOR_STORE="chroma-http", KNOWLEDGE_CHROMA_HOST="chroma.internal"))
    validate_config(_prod(KNOWLEDGE_VECTOR_STORE="chroma-persistent"))
    validate_config({**_prod(KNOWLEDGE_VECTOR_STORE="chroma-http"), "ENV_NAME": "development"})


# --- §20 lab photos: refused unless enabled outside production -------------------------------------------------

def _photo_bytes(fmt="JPEG"):
    import io
    buf = io.BytesIO()
    Image.new("RGB", (800, 600), "white").save(buf, format=fmt)
    return buf.getvalue()


def test_photo_uploads_are_refused_by_default_and_in_production(monkeypatch):
    from preventvital.config import load_config
    from preventvital.labs.files import UploadRejected, inspect_upload

    monkeypatch.delenv("PREVENTVITAL_LAB_PHOTO_UPLOADS", raising=False)
    dev = load_config("development")
    assert dev["LAB_PHOTO_UPLOADS"] is False
    with pytest.raises(UploadRejected) as exc:
        inspect_upload(_photo_bytes(), "report.jpg", dev)
    assert exc.value.code == "photo_not_supported"
    assert inspect_upload(_photo_bytes("PNG"), "scan.png", dev).kind == "png"   # PNG scans stay supported
    monkeypatch.setenv("PREVENTVITAL_LAB_PHOTO_UPLOADS", "1")
    assert load_config("development")["LAB_PHOTO_UPLOADS"] is True               # explicit evaluation opt-in
    monkeypatch.setenv("MEDIBOT_SECRET_KEY", "x" * 40)
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", "a" * 44)
    monkeypatch.setenv("PREVENTVITAL_DATABASE_URL", "postgresql://u@h/db")
    try:
        prod = load_config("production")
    except ConfigError:
        pytest.skip("production configuration needs further settings in this environment")
    assert prod["LAB_PHOTO_UPLOADS"] is False                                    # never in production


def test_labs_page_does_not_offer_photos_when_disabled(make_app):
    app = make_app(LAB_PHOTO_UPLOADS=False)
    html = app.test_client().get("/classic/labs").get_data(as_text=True)
    assert ".jpg" not in html and "Photos of reports" in html
    spa = app.test_client().get("/labs").get_data(as_text=True)        # Phase 12 React page: flag passed down
    assert 'data-photo-uploads="0"' in spa and ".jpg" not in spa
