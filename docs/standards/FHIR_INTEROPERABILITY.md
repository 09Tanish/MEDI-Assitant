# FHIR interoperability preparation (Phase 20, DQ-14)

Code: `preventvital/dataquality/fhir.py`. Tests: `tests/dataquality/test_fhir.py`.
**Internal prototype only. No exchange endpoint, no real data, no conformance claim.**

## Versions researched (2026-12-18)

* HL7 FHIR **R4 v4.0.1** (mixed normative/STU) is the target; R5 (5.0.0) supersedes it, but ABDM is built on R4.
* **FHIR Implementation Guide for ABDM v6.5.0** (NRCeS, release, based on R4). Profiles include Patient, Observation,
  ObservationVitalSigns, ObservationBodyMeasurement, DiagnosticReportLab, DocumentReference, Specimen, Condition,
  Practitioner, Organization.
* ABDM `Observation.code.coding` is sliced **closed by system** with slices for `http://loinc.org` and
  `http://snomed.info/sct`; `code.text` is allowed. A local code system therefore does not fit the profile.
* OHDSI OMOP CDM (v5.4 current) reviewed for future analytics mapping only; nothing implemented.

## Prototype

`build_bundle(fixture, shape)` accepts only fixtures marked `"synthetic": true` (otherwise `NotSynthetic`) and emits a
`collection` Bundle with Patient (pseudonymous identifier), Observation, DiagnosticReport, DocumentReference,
Provenance, Condition (text, self-reported, unverified), Consent and Device. Every resource carries a synthetic
`meta.tag`.

* Values: UCUM `valueQuantity` with the printed decimal preserved; censored results keep the comparator;
  qualitative results as `valueString`; missing values as `dataAbsentReason` (obs-6 respected).
* Reference ranges: the printed text only (`referenceRange.text`); nothing derived.
* Provenance: the agent is the patient (`patient confirmed`); no clinician is invented.
* `shape="internal"`: a local, non-resolvable test code system plus text.
  `shape="abdm_shape"`: `code.text` only, because our LOINC codes are unverified and SNOMED CT is not licensed.
  No `meta.profile` is set in either shape.
* `validate_bundle` checks required elements, status codes and dangling references. It is **not** an IG validator;
  no official FHIR validator was run.

## Not done (outside Phase 20)

Exchange endpoints, ABDM HIP/HIU integration, consent artefacts, official validator runs, terminology bindings.
