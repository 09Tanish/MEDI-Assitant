"""DQ-14: FHIR R4 internal prototype on synthetic data only."""
from __future__ import annotations

import json

import pytest

from preventvital.dataquality import fhir

FIXTURE = {
    "synthetic": True, "patient_pseudonym": "SYN-0001", "sample_date": "2026-03-12", "device": "Synthetic meter",
    "provenance": "ocr_extracted", "conditions": ["Synthetic self-reported condition"],
    "consent": {"purpose": "lab_report_processing", "granted": True},
    "observations": [
        {"test_id": "glucose_fasting", "test_name": "Fasting plasma glucose", "value": "104", "unit": "mg/dL",
         "reference_range_text": "70 - 100", "printed_flag": "H"},
        {"test_id": "tsh", "test_name": "TSH", "value": "<0.01", "unit": "µIU/mL"},
        {"test_id": "urine_glucose", "test_name": "Urine glucose", "value": "Negative", "unit": None},
        {"test_id": "hba1c", "test_name": "HbA1c", "value": None, "unit": "%"},
        {"test_id": "odd", "test_name": "Odd unit", "value": "3", "unit": "widgets/L", "amended": True},
    ],
}


def _by_type(bundle):
    out = {}
    for e in bundle["entry"]:
        out.setdefault(e["resource"]["resourceType"], []).append(e["resource"])
    return out


def test_bundle_has_every_prototype_resource_and_validates():
    b = fhir.build_bundle(FIXTURE)
    assert fhir.validate_bundle(b) == []
    assert set(_by_type(b)) == {"Patient", "Device", "DocumentReference", "Observation", "DiagnosticReport",
                                "Provenance", "Condition", "Consent"}


def test_observations_keep_values_units_and_absence_faithfully():
    obs = _by_type(fhir.build_bundle(FIXTURE))["Observation"]
    glucose, tsh, urine, a1c, odd = obs
    assert glucose["valueQuantity"] == {"value": "104", "unit": "mg/dL", "system": "http://unitsofmeasure.org",
                                        "code": "mg/dL"}
    assert glucose["referenceRange"] == [{"text": "70 - 100"}]          # printed text only
    assert tsh["valueQuantity"]["comparator"] == "<" and tsh["valueQuantity"]["code"] == "u[IU]/mL"
    assert urine["valueString"] == "Negative"
    assert "value" not in json.dumps(a1c).replace("valueQuantity", "") or "dataAbsentReason" in a1c
    assert a1c["dataAbsentReason"]["text"] == "not recorded"          # missing is explicit, never zero
    assert odd["valueQuantity"] == {"value": "3", "unit": "widgets/L"} and odd["status"] == "corrected"


def test_no_unverified_terminology_and_no_fabricated_clinician():
    text = json.dumps(fhir.build_bundle(FIXTURE))
    assert "loinc.org" not in text and "snomed" not in text.lower()
    assert "Practitioner" not in text
    for r in (e["resource"] for e in fhir.build_bundle(FIXTURE)["entry"]):
        assert fhir.SYNTHETIC_TAG in r["meta"]["tag"]


def test_real_data_is_refused():
    with pytest.raises(fhir.NotSynthetic):
        fhir.build_bundle({**FIXTURE, "synthetic": False})
    with pytest.raises(fhir.NotSynthetic):
        fhir.build_bundle({k: v for k, v in FIXTURE.items() if k != "synthetic"})


def test_validator_catches_structural_problems():
    b = fhir.build_bundle(FIXTURE)
    obs = _by_type(b)["Observation"][0]
    obs["status"] = "made-up"
    del obs["code"]
    _by_type(b)["DiagnosticReport"][0]["result"].append({"reference": "Observation/missing"})
    problems = fhir.validate_bundle(b)
    assert "Observation.status invalid" in problems and "Observation.code missing" in problems
    assert "dangling reference Observation/missing" in problems


def test_abdm_shape_uses_only_text_codes_and_claims_no_profile():
    """ABDM IG v6.5.0 slices Observation.code.coding closed to LOINC and SNOMED CT systems. With no verified LOINC
    and no SNOMED licence, the ABDM-shaped output carries code.text only and never sets meta.profile."""
    b = fhir.build_bundle(FIXTURE, shape="abdm_shape")
    assert fhir.validate_bundle(b) == []
    for o in _by_type(b)["Observation"]:
        assert set(o["code"]) == {"text"}
    text = json.dumps(b)
    assert "loinc.org" not in text and "snomed.info" not in text and '"profile"' not in text
    with pytest.raises(ValueError):
        fhir.build_bundle(FIXTURE, shape="abdm")
