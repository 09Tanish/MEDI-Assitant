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
* `validate_bundle` checks required elements, status codes and dangling references. It is **not** an IG validator.
* `exchange_json(bundle)` (20B) serialises with `Quantity.value` as a JSON number carrying exactly the original digits.

## Official validator run (Phase 20B, 2026-12-20)

The official HL7 validator library (`org.hl7.fhir.validation` 7.0.10) was run offline on the synthetic fixture,
against R4 core 4.0.1 and NRCeS ABDM IG 6.5.0. Record: `docs/evaluation/phase20b_fhir_validation.json`;
reproduce with `tools/fhir_validation/run.sh`.

* R4 core, before the fixes: 62 errors across the two shapes. The validator found four real defects:
  - references did not resolve inside the Bundle;
  - Quantity.value was written as a string;
  - Consent failed ppc-1;
  - Condition.verificationStatus had no code.
* R4 core, after the fixes: **0 errors**. Warnings remain by design: no performer, no narrative, a local code system,
  and text-only extensible bindings.
* ABDM IG 6.5.0: **not conformant**. See `ABDM_INTEROPERABILITY_PREPARATION.md`.

## Not done (outside Phase 20)

Exchange endpoints, ABDM HIP/HIU integration, consent artefacts, terminology-server validation of bindings.
