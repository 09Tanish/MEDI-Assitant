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


# --- Phase 20B: defects found by the official HL7 validator (docs/evaluation/phase20b_fhir_validation.json) ---

def test_bundle_references_use_the_entry_fullurls():
    b = fhir.build_bundle(FIXTURE)
    full = {e["fullUrl"] for e in b["entry"]}
    refs = [r for e in b["entry"] for r in fhir._references(e["resource"])]
    assert refs and all(r.startswith("urn:uuid:") and r in full for r in refs)


def test_exchange_json_writes_quantities_as_numbers_with_the_original_digits():
    b = fhir.build_bundle({**FIXTURE, "observations": [
        {"test_id": "x", "test_name": "X", "value": "5.10", "unit": "mmol/L"},
        {"test_id": "y", "test_name": "Y", "value": "104", "unit": "mg/dL"}]})
    text = fhir.exchange_json(b)
    assert '"value": 5.10' in text and '"value": 104' in text      # trailing zero kept, not 5.1
    parsed = json.loads(text)
    vals = [e["resource"]["valueQuantity"]["value"] for e in parsed["entry"] if "valueQuantity" in e["resource"]]
    assert vals == [5.1, 104]
    assert _by_type(b)["Observation"][0]["valueQuantity"]["value"] == "5.10"    # in-memory text is untouched


def test_exchange_json_refuses_a_value_that_is_not_a_plain_decimal():
    b = fhir.build_bundle(FIXTURE)
    obs = _by_type(b)["Observation"][0]
    obs["valueQuantity"]["value"] = "1e3"
    with pytest.raises(ValueError):
        fhir.exchange_json(b)


def test_required_bindings_use_fhir_core_codes_only_and_keep_text():
    t = _by_type(fhir.build_bundle(FIXTURE))
    vs = t["Condition"][0]["verificationStatus"]
    assert vs["coding"][0]["code"] == "unconfirmed" and vs["text"] == "self-reported; unverified"
    consent = t["Consent"][0]
    assert consent["scope"]["coding"][0]["code"] == "patient-privacy"
    assert "not legally reviewed" in consent["policyRule"]["text"] and "policy" not in consent
    dar = t["Observation"][3]["dataAbsentReason"]
    assert dar["coding"][0]["code"] == "unknown" and dar["text"] == "not recorded"


def test_recorded_validator_run_has_no_core_errors_and_claims_no_abdm_conformance():
    from pathlib import Path
    rec = json.loads((Path(__file__).resolve().parents[2] / "docs/evaluation/phase20b_fhir_validation.json")
                     .read_text(encoding="utf-8"))
    assert rec["conformance_claim"] == "none" and rec["synthetic_data_only"] is True
    assert rec["run_after_fixes_r4_core"]["errors"] == []
    assert sum(v.get("error", 0) for v in rec["run_before_fixes"]["counts"].values()) == 62
    cls = rec["run_abdm_ig_6_5_0"]["errors_by_classification"]
    assert cls["blocked_by_policy_no_fabricated_clinician"] == 1
    assert cls["blocked_by_policy_no_machine_interpretation"] == 1
    assert "NOT conformant" in " ".join(rec["interpretation"])
