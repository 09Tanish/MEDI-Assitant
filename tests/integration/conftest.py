"""Fixtures for the Phase 13 integration tests. Every user, report and value is SYNTHETIC."""
from tests.foundation.conftest import api, db_session, make_app, new_api  # noqa: F401
from tests.vita.conftest import app  # noqa: F401  (knowledge index holding one approved synthetic document)
