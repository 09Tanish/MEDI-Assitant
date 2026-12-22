"""Phase 20B: the 13 catalogue LOINC mappings checked against LOINC 2.83 (automated lookup, not a human review)."""
from __future__ import annotations

import copy
import json

import pytest

from preventvital.dataquality import loinc

EXPECTED_DISPLAY = {  # as returned by tx.fhir.org $lookup, LOINC 2.83, 2026-12-20
    "4548-4": "Hemoglobin A1c/Hemoglobin.total in Blood",
    "1558-6": "Fasting glucose [Mass/volume] in Serum or Plasma",
    "2093-3": "Cholesterol [Mass/volume] in Serum or Plasma",
    "2085-9": "Cholesterol in HDL [Mass/volume] in Serum or Plasma",
    "2571-8": "Triglyceride [Mass/volume] in Serum or Plasma",
    "718-7": "Hemoglobin [Mass/volume] in Blood",
    "2160-0": "Creatinine [Mass/volume] in Serum or Plasma",
    "1742-6": "Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma",
    "1920-8": "Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma",
    "3016-3": "Thyrotropin [Units/volume] in Serum or Plasma",
    "62292-8": "25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Mass/volume] in Serum or Plasma",
    "2132-9": "Cobalamin (Vitamin B12) [Mass/volume] in Serum or Plasma",
    "18262-6": "Cholesterol in LDL [Mass/volume] in Serum or Plasma by Direct assay",
    "13457-7": "Cholesterol in LDL [Mass/volume] in Serum or Plasma by calculation",
    "2089-1": "Cholesterol in LDL [Mass/volume] in Serum or Plasma",
}


def _checks():
    for m in loinc.registry()["mappings"]:
        if m.get("release_check"):
            yield m["test_id"], m["loinc"], m["release_check"]
        for c in m.get("candidates", []):
            yield m["test_id"], c["loinc"], c["release_check"]


def test_all_13_mappings_were_checked_against_a_named_release_and_none_is_verified():
    s = loinc.summary()
    assert sum(s["counts"].values()) == 13 and s["release_checked"] == 13
    assert s["counts"]["verified_exact"] == 0 and s["counts"]["candidate"] == 12
    codes = {code: rc for _, code, rc in _checks()}
    assert set(codes) == set(EXPECTED_DISPLAY)
    for code, rc in codes.items():
        assert rc["release"] == "LOINC 2.83" and rc["status"] == "ACTIVE"
        assert rc["display_in_release"] == EXPECTED_DISPLAY[code]
        assert rc["cross_check_agrees"] is True                  # NLM Clinical Tables gives the same display
        assert "NOT a terminology review" in rc["checked_by"]
        assert len(rc["primary_response_sha256"]) == 64


def test_axes_in_release_match_the_assessment_for_the_single_code_mappings():
    for m in loinc.registry()["mappings"]:
        rc = m.get("release_check")
        if not rc:
            continue
        axis_diffs = [d for d in rc["differences_from_catalogue_description"] if not d.startswith("display:")]
        assert axis_diffs == [], (m["test_id"], axis_diffs)


def test_an_automated_lookup_cannot_promote_a_mapping_to_verified_exact():
    data = copy.deepcopy(loinc.registry())
    m = data["mappings"][0]
    m["category"] = "verified_exact"
    m["evidence"].update(verified_against_release="LOINC 2.83", verifier="automated lookup via tx.fhir.org",
                         date="2026-12-20", source="tx.fhir.org")
    with pytest.raises(loinc.MappingRegistryError, match="not a named human verifier"):
        loinc.validate(data)


def test_an_incomplete_release_check_is_refused():
    data = copy.deepcopy(loinc.registry())
    del data["mappings"][1]["release_check"]["release"]
    with pytest.raises(loinc.MappingRegistryError, match="incomplete"):
        loinc.validate(data)


def test_the_wrong_phase20_ldl_method_label_is_gone_everywhere():
    ldl = loinc.mapping("ldl_cholesterol")
    assert all(c["method"] != "direct measurement" for c in ldl["candidates"])
    assert json.dumps(ldl).count("direct measurement") == 1          # only inside the correction note
    from pathlib import Path
    cat = (Path(loinc.__file__).resolve().parents[1] / "labs" / "catalogue.json").read_text(encoding="utf-8")
    assert "directly measured (e.g. 2089-1)" not in cat and "18262-6" in cat
