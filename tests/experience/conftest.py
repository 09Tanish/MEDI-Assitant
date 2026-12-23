"""Fixtures for Phase 22. Every report, value, appointment and account here is SYNTHETIC."""
from __future__ import annotations

from tests.foundation.conftest import api, app, db_session, make_admin, make_app, new_api  # noqa: F401
from tests.interpretation.conftest import confirm_report, confirmed, consented, patient, staff  # noqa: F401

E = "/api/v1/experience"
