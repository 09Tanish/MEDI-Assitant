"""Fixtures for personal health data tests (PR 9). Every value here is SYNTHETIC."""

from __future__ import annotations

import pytest

from tests.foundation.conftest import PASSWORD, Api, api, app, db_session, make_admin, make_app, new_api  # noqa: F401

H = "/api/v1/health"
WHEN = "2026-12-10T08:30:00+05:30"


def bp(sys=128, dia=82, **kw):
    body = {"kind": "blood_pressure", "values": {"systolic": sys, "diastolic": dia}, "unit": "mmHg",
            "measured_at": WHEN, "method": "automated_upper_arm",
            "context": {"position": "sitting", "arm": "left", "rested_minutes": 5, "setting": "home"}}
    body.update(kw)
    return body


def single(kind, value, unit, when=WHEN, **kw):
    return {"kind": kind, "values": {"value": value}, "unit": unit, "measured_at": when, **kw}


def tracked(client, *, history=False):
    """A signed-in synthetic user with the health consents given."""
    client.register()
    assert client.grant("health_data_storage").status_code in (200, 201)
    assert client.grant("health_tracking").status_code in (200, 201)
    if history:
        assert client.grant("medical_history_storage").status_code in (200, 201)
    return client


@pytest.fixture()
def user(api):  # noqa: F811 - the foundation `api` fixture
    return tracked(api, history=True)
