import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# Tests never use development key files or real configuration.
os.environ.setdefault("PREVENTVITAL_ENV", "testing")
for _var in ("DATABASE_URL", "PREVENTVITAL_DATABASE_URL", "PREVENTVITAL_DATA_KEYS"):
    os.environ.pop(_var, None)

import pytest  # noqa: E402

from tests.contract import recorder  # noqa: E402


@pytest.fixture(autouse=True)
def _answers_keep_their_form():
    """Every answer of the API in every test has the form that docs/api/openapi.json describes."""
    recorder.found.clear()
    yield
    if recorder.found:
        pytest.fail("The API no longer matches docs/api/openapi.json. If this is intended, make it again with "
                    "tools/api_contract.py and review the change:\n" + "\n".join(sorted(set(recorder.found))[:20]))


def pytest_sessionfinish():
    recorder.finish()
