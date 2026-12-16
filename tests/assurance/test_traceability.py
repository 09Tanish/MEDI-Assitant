"""Requirements traceability (Phase 9B)."""

from tools import check_traceability


def test_traceability_references_resolve():
    assert check_traceability.problems() == []
