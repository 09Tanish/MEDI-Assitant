"""FHIR R4 internal prototype (DQ-14). SYNTHETIC DATA ONLY; no endpoint, no network, no conformance claim.

Builds a transaction-style Bundle (Patient, Observation, DiagnosticReport, DocumentReference, Provenance, Condition,
Consent, Device) from a synthetic fixture so the data-quality model can be checked against FHIR R4 structure.

Deliberate limits:
  * `build_bundle` refuses any input that is not explicitly marked synthetic (`"synthetic": true`), and every
    resource carries a meta.tag saying so. There is no function that reads the database.
  * Test identity uses a LOCAL code system only. The catalogue's LOINC codes are unverified [CLINICAL]
    (docs/standards/LOINC_MAPPING.md), so no LOINC coding is emitted. No SNOMED CT concept is emitted (licensing
    not established: docs/standards/SNOMED_LICENSING.md); conditions are text only.
  * Units use UCUM codes from the unit registry (http://unitsofmeasure.org); a unit outside the registry is sent
    as text only (no system/code), never guessed.
  * Clinician identity is never fabricated: a clinician-recorded value names no practitioner.
  * Phase 20B: output was run through the official HL7 validator (org.hl7.fhir.validation 7.0.10) against R4 core
    and the NRCeS ABDM IG 6.5.0 (docs/evaluation/phase20b_fhir_validation.json). R4 core: 0 errors after the fixes
    it found. ABDM: NOT conformant, and partly cannot be by policy (no fabricated clinician, no machine conclusion,
    raw reports not exported). Nothing here claims conformance to any implementation guide.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone

from . import model as M
from ..measures import units as U

FHIR_VERSION = "4.0.1"
PROTOTYPE_VERSION = "dq-fhir-prototype-1.1.0"
LOCAL_TEST_SYSTEM = "urn:preventvital:prototype:lab-test"   # local, non-resolvable; not a terminology claim
SYNTHETIC_TAG = {"system": "urn:preventvital:prototype:tag", "code": "synthetic",
                 "display": "Synthetic test data - not a real person"}
_PROV_ACTIVITY = {M.LAB_ORIGINATED: "laboratory_report_transcribed", M.OCR_EXTRACTED: "text_recognition",
                  M.PATIENT_CORRECTED: "patient_correction", M.PATIENT_CONFIRMED: "patient_confirmation",
                  M.SELF_REPORTED: "self_report", M.DEVICE_IMPORTED: "device_import",
                  M.CLINICIAN_RECORDED: "clinician_entry_unverified", M.DERIVED: "calculation"}

# Minimal R4 required elements (cardinality 1..*) checked by `validate_resource`.
REQUIRED = {
    "Patient": (), "Device": (),
    "Observation": ("status", "code"),
    "DiagnosticReport": ("status", "code"),
    "DocumentReference": ("status", "content"),
    "Provenance": ("target", "recorded", "agent"),
    "Condition": ("subject",),
    "Consent": ("status", "scope", "category"),
}
STATUS_VALUES = {
    "Observation": {"registered", "preliminary", "final", "amended", "corrected", "cancelled", "entered-in-error",
                    "unknown"},
    "DiagnosticReport": {"registered", "partial", "preliminary", "final", "amended", "corrected", "appended",
                         "cancelled", "entered-in-error", "unknown"},
    "DocumentReference": {"current", "superseded", "entered-in-error"},
    "Consent": {"draft", "proposed", "active", "rejected", "inactive", "entered-in-error"},
}


class NotSynthetic(ValueError):
    pass


def _id() -> str:
    return str(uuid.uuid4())


def _ref(rid: str) -> str:
    # Entries carry fullUrl urn:uuid:<id>, so references inside the Bundle use the same form (FHIR R4 Bundle
    # resolution rules; the HL7 validator could not resolve "Type/id" against a non-RESTful fullUrl, 20B run).
    return f"urn:uuid:{rid}"


# FHIR core infrastructure codes only (no clinical terminology): data-absent-reason and condition-ver-status are
# defined by HL7 in R4 itself (terminology.hl7.org), with required/extensible bindings in the base resources.
_DAR = "http://terminology.hl7.org/CodeSystem/data-absent-reason"
_VER = "http://terminology.hl7.org/CodeSystem/condition-ver-status"
_SCOPE = "http://terminology.hl7.org/CodeSystem/consentscope"


def _meta() -> dict:
    return {"tag": [SYNTHETIC_TAG]}


def _quantity(value: str, unit_text: str | None, comparator: str | None) -> dict:
    # The decimal is kept as TEXT in the prototype so no precision is lost to binary floating point. (A JSON
    # serialiser for exchange would have to write it as a JSON number with the same digits.)
    q: dict = {"value": value}
    u = U.get_registry().resolve(unit_text) if unit_text else None
    if u is not None:
        q.update(unit=u.code, system="http://unitsofmeasure.org", code=u.ucum)
    elif unit_text:
        q["unit"] = unit_text
    if comparator:
        q["comparator"] = comparator
    return q


# Shapes. "internal": local test coding plus text. "abdm_shape": the ABDM FHIR IG v6.5.0 Observation profile slices
# Observation.code.coding CLOSED by system (only http://loinc.org and http://snomed.info/sct); our LOINC codes are
# unverified and SNOMED CT is not licensed (W07), so this shape carries code.text ONLY. It is a structural
# preparation, never a conformance claim: no meta.profile is set and nothing is validated against the IG.
SHAPES = ("internal", "abdm_shape")


def _observation(o: dict, patient_ref: str, device_ref: str | None, sample_date: str,
                 shape: str = "internal") -> dict:
    kind = M.classify_value_text(o.get("value"))
    code = ({"text": o["test_name"]} if shape == "abdm_shape"
            else {"coding": [{"system": LOCAL_TEST_SYSTEM, "code": o["test_id"]}], "text": o["test_name"]})
    res = {"resourceType": "Observation", "id": _id(), "meta": _meta(),
           "status": "corrected" if o.get("amended") else "final",
           "code": code,
           "subject": {"reference": patient_ref}, "effectiveDateTime": o.get("sample_date") or sample_date}
    if kind["kind"] in ("quantitative", "censored"):
        res["valueQuantity"] = _quantity(kind["value"], o.get("unit"), o.get("comparator") or kind["comparator"])
    elif kind["kind"] == "qualitative":
        res["valueString"] = kind["value"]
    else:
        missing = kind["kind"] == "missing"
        res["dataAbsentReason"] = {"coding": [{"system": _DAR, "code": "unknown" if missing else "not-performed"}],
                                   "text": "not recorded" if missing else "not measured"}
    if o.get("reference_range_text"):
        res["referenceRange"] = [{"text": o["reference_range_text"]}]   # printed text only; nothing derived
    if o.get("printed_flag"):
        res["note"] = [{"text": f"Flag printed by the laboratory: {o['printed_flag']}"}]
    if device_ref:
        res["device"] = {"reference": device_ref}
    return res


def build_bundle(fixture: dict, shape: str = "internal") -> dict:
    """Bundle for one SYNTHETIC report. Raises NotSynthetic for anything not explicitly marked synthetic."""
    if shape not in SHAPES:
        raise ValueError(f"unknown shape {shape!r}")
    if fixture.get("synthetic") is not True:
        raise NotSynthetic("The FHIR prototype accepts synthetic fixtures only.")
    pid, dev = _id(), None
    entries = [{"resourceType": "Patient", "id": pid, "meta": _meta(),
                "identifier": [{"system": "urn:preventvital:prototype:synthetic-patient",
                                "value": fixture["patient_pseudonym"]}]}]
    pref = _ref(pid)
    if fixture.get("device"):
        dev = _id()
        entries.append({"resourceType": "Device", "id": dev, "meta": _meta(),
                        "deviceName": [{"name": fixture["device"], "type": "user-friendly-name"}]})
    doc = {"resourceType": "DocumentReference", "id": _id(), "meta": _meta(), "status": "current",
           "subject": {"reference": pref},
           "content": [{"attachment": {"contentType": fixture.get("content_type", "application/pdf"),
                                       "title": "Synthetic laboratory report (content not included)"}}]}
    entries.append(doc)
    obs = [_observation(o, pref, _ref(dev) if dev else None, fixture["sample_date"], shape)
           for o in fixture["observations"]]
    entries.extend(obs)
    entries.append({"resourceType": "DiagnosticReport", "id": _id(), "meta": _meta(), "status": "final",
                    "code": {"text": "Laboratory report (synthetic)"}, "subject": {"reference": pref},
                    "effectiveDateTime": fixture["sample_date"],
                    "result": [{"reference": _ref(o['id'])} for o in obs],
                    "presentedForm": [{"title": "See DocumentReference"}]})
    source = fixture.get("provenance", M.LAB_ORIGINATED)
    entries.append({"resourceType": "Provenance", "id": _id(), "meta": _meta(),
                    "target": [{"reference": _ref(o['id'])} for o in obs],
                    "recorded": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "activity": {"text": _PROV_ACTIVITY[source]},
                    "agent": [{"who": {"reference": pref}, "type": {"text": "patient confirmed the values"}}],
                    "entity": [{"role": "source", "what": {"reference": _ref(doc['id'])}}]})
    for c in fixture.get("conditions", []):
        entries.append({"resourceType": "Condition", "id": _id(), "meta": _meta(), "subject": {"reference": pref},
                        "code": {"text": c},
                        "verificationStatus": {"coding": [{"system": _VER, "code": "unconfirmed"}],
                                               "text": "self-reported; unverified"}})
    if fixture.get("consent"):
        entries.append({"resourceType": "Consent", "id": _id(), "meta": _meta(),
                        "status": "active" if fixture["consent"]["granted"] else "rejected",
                        "scope": {"coding": [{"system": _SCOPE, "code": "patient-privacy"}],
                                  "text": "patient-privacy"},
                        "category": [{"text": fixture["consent"]["purpose"]}],
                        # R4 ppc-1 needs policy or policyRule. Stated as text: it names the app's own consent
                        # record, not a legal policy or a reviewed one [LEGAL].
                        "policyRule": {"text": "PreventVital in-app consent record (prototype; not legally reviewed)"},
                        "patient": {"reference": pref}})
    return {"resourceType": "Bundle", "id": _id(), "meta": _meta(), "type": "collection",
            "entry": [{"fullUrl": f"urn:uuid:{r['id']}", "resource": r} for r in entries]}


def validate_resource(r: dict) -> list[str]:
    """Structural checks only (required elements, status codes, references inside the bundle). Not a FHIR
    validator and not a conformance test."""
    problems = []
    rt = r.get("resourceType")
    if rt not in REQUIRED:
        return [f"unsupported resourceType {rt!r}"]
    for f in REQUIRED[rt]:
        if r.get(f) in (None, [], {}):
            problems.append(f"{rt}.{f} missing")
    if rt in STATUS_VALUES and r.get("status") not in STATUS_VALUES[rt]:
        problems.append(f"{rt}.status invalid")
    if SYNTHETIC_TAG not in (r.get("meta") or {}).get("tag", []):
        problems.append(f"{rt} not tagged synthetic")
    q = r.get("valueQuantity")
    if q is not None and not isinstance(q.get("value"), str):
        problems.append("valueQuantity.value must keep decimal text in the prototype")
    return problems


def validate_bundle(b: dict) -> list[str]:
    ids = {e.get("fullUrl") for e in b.get("entry", [])}
    problems = []
    for e in b.get("entry", []):
        r = e["resource"]
        problems += validate_resource(r)
        for ref in _references(r):
            if ref not in ids:
                problems.append(f"dangling reference {ref}")
    return problems


def _references(node) -> list[str]:
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "reference" and isinstance(v, str):
                out.append(v)
            else:
                out += _references(v)
    elif isinstance(node, list):
        for v in node:
            out += _references(v)
    return out


_DEC = re.compile(r'"__pv_decimal__(-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?)"')


def exchange_json(bundle: dict) -> str:
    """Serialise for exchange: Quantity.value becomes a JSON NUMBER written with exactly the original digits
    (FHIR R4 JSON requires a number; the in-memory prototype keeps text so no precision is lost). A value that is
    not a plain decimal is refused rather than rewritten."""
    def walk(node):
        if isinstance(node, dict):
            out = {}
            for k, v in node.items():
                if k == "valueQuantity" and isinstance(v, dict) and isinstance(v.get("value"), str):
                    if not re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", v["value"]):
                        raise ValueError("valueQuantity.value is not a plain decimal; refusing to rewrite it")
                    v = {**v, "value": "__pv_decimal__" + v["value"]}
                out[k] = walk(v)
            return out
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node
    return _DEC.sub(r"\1", json.dumps(walk(bundle), ensure_ascii=False, indent=1))
