"""Fixtures for VITA tests (Phase 10). Every user, value, report and document here is SYNTHETIC."""

from __future__ import annotations

import pytest

from tests.foundation.conftest import PASSWORD, Api, api, db_session, make_app, new_api  # noqa: F401
from tests.health.conftest import H, bp, single, tracked  # noqa: F401
from tests.interpretation.conftest import confirm_report  # noqa: F401
from tests.knowledge.conftest import QUELLIN, ingest, kconfig

V = "/api/v1/vita"


@pytest.fixture()
def app(make_app, tmp_path):  # noqa: F811 - VITA needs a knowledge index directory
    flask_app = make_app(**kconfig(tmp_path))
    ingest(flask_app, QUELLIN, "quellin.md", approve=True)
    return flask_app


def grant(client: Api, *purposes: str) -> Api:
    for p in purposes:
        assert client.grant(p).status_code in (200, 201), p
    return client


def person(client: Api, *, personal=True, memory=False, labs=False, history=True) -> Api:
    """A signed-in synthetic user with the chosen consents (none is preselected)."""
    tracked(client, history=history)
    if personal:
        grant(client, "personalized_ai")
    if memory:
        grant(client, "conversation_memory")
    if labs:
        grant(client, "lab_report_processing")
    return client


def ask(client: Api, message: str, **kw):
    return client.post(f"{V}/messages", {"message": message, **kw})
