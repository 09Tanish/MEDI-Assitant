"""Fixtures for lab report tests. All reports are synthetic (tools/lab_samples.py)."""
from __future__ import annotations

import io
import shutil
import sys
from functools import cache
from pathlib import Path

import pytest

from tests.foundation.conftest import PASSWORD, Api, api, app, db_session, make_app, new_api  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import lab_samples  # noqa: E402

HAS_TESSERACT = shutil.which("tesseract") is not None
needs_ocr = pytest.mark.skipif(not HAS_TESSERACT, reason="tesseract-ocr is not installed")


@cache
def sample(name: str) -> tuple[bytes, str]:
    return lab_samples.sample(name)


def upload(client: Api, data: bytes, filename: str = "report.pdf", field: str = "file"):
    if client.csrf is None:
        client.refresh_csrf()
    return client.client.post("/api/v1/labs/reports", data={field: (io.BytesIO(data), filename)},
                              headers={"X-CSRF-Token": client.csrf}, content_type="multipart/form-data")


def consented(client: Api, email: str | None = None) -> dict:
    user = client.register(email)
    assert client.grant("health_data_storage").status_code == 201
    assert client.grant("lab_report_processing").status_code == 201
    return user


def verify_unsure(client: Api, rid: str, exclude: list[str] | tuple = ()) -> None:
    """What the check page asks of a person before saving: compare every unsure value with the report (UX-03)."""
    base = f"/api/v1/labs/reports/{rid}/observations"
    for o in client.get(base).get_json()["observations"]:
        if o["unsure_fields"] and o["id"] not in exclude and o["status"] == "pending":
            r = client.patch(f"{base}/{o['id']}", {"verified_fields": o["unsure_fields"]})
            assert r.status_code == 200, r.get_json()


@pytest.fixture()
def lab_api(api):  # noqa: F811 - pytest fixture injection
    consented(api)
    return api


@pytest.fixture()
def uploaded(lab_api):
    """A processed synthetic text report awaiting review: (api, report json)."""
    data, ext = sample("report_text_basic")
    resp = upload(lab_api, data, "synthetic" + ext)
    assert resp.status_code == 201, resp.get_json()
    return lab_api, resp.get_json()["report"]


def cfg(flask_app) -> dict:
    return flask_app.extensions["preventvital"].cfg
