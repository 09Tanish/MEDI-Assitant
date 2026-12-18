"""Phase 20 DQ-04: the LOINC mapping assessment never verifies itself and never invents codes."""
from __future__ import annotations

import copy
import json

import pytest

from preventvital.dataquality import loinc as L
from preventvital.labs.catalogue import get_catalogue


def test_every_catalogue_test_is_assessed_and_none_is_verified_without_evidence():
    reg = L.registry()
    cat = get_catalogue()
    assert {m["test_id"] for m in reg["mappings"]} == set(cat.tests)
    assert reg["loinc_release_checked"] is None
    assert L.summary()["counts"]["verified_exact"] == 0
    for m in reg["mappings"]:
        # the assessment carries the catalogue's code, never a new one
        assert m.get("loinc") == cat.tests[m["test_id"]].loinc
        assert m["biochemist_review"] == "required" and m["open_questions"]


def test_method_dependent_ldl_is_not_given_a_single_code():
    m = L.mapping("ldl_cholesterol")
    assert m["category"] == "method_specific" and m["loinc"] is None
    assert {c["method"] for c in m["candidates"]} == {"direct measurement", "calculated"}


def test_unknown_tests_are_unmapped_not_guessed():
    assert L.mapping("glucose_random") == {"test_id": "glucose_random", "category": "unmapped", "loinc": None,
                                           "evidence": None}
    assert not L.is_verified("hba1c")


def _reg(**change):
    data = copy.deepcopy(json.loads(L.PATH.read_text(encoding="utf-8")))
    data["mappings"][0].update(change)
    return data


@pytest.mark.parametrize("change", [
    {"category": "verified_exact"},                                                     # no evidence
    {"category": "verified_exact", "evidence": {"verifier": "someone", "source": "x"}},  # no release, no date
    {"category": "approved"},                                                           # unknown category
    {"loinc": "4548-5"},                                                                # bad check digit
    {"loinc": "ABC"},
    {"category": "unmapped"},                                                           # unmapped with a code
    {"category": "ambiguous"},                                                          # ambiguous picking one
])
def test_registry_refuses_self_verification_and_malformed_codes(change):
    with pytest.raises(L.MappingRegistryError):
        L.validate(_reg(**change))


def test_full_evidence_is_what_verification_takes():
    ok = _reg(category="verified_exact", evidence={"verified_against_release": "LOINC 2.xx", "verifier": "Named",
                                                   "date": "2027-01-01", "source": "release file"})
    assert L.validate(ok)


def test_engines_keep_rejecting_unverified_terminology():
    from preventvital.risk.service import terminology_verified
    assert get_catalogue().review["status"] == "PENDING_REVIEW"
    assert terminology_verified() is False
