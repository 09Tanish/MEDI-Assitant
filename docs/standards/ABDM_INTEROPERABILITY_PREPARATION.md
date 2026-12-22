# ABDM interoperability preparation and decision record (Phase 20B)

**Status: preparation only. Not conformant. No ABDM registration, HIP/HIU integration, endpoint or exchange.**
Synthetic data only. Evidence: `docs/evaluation/phase20b_fhir_validation.json`. [SPEC] [LEGAL] [CLINICAL]

## What was checked

* The NRCeS FHIR IG for ABDM, package `ndhm.in` 6.5.0 (FHIR 4.0.1), was downloaded from
  `https://nrces.in/ndhm/fhir/r4/package.tgz` (sha256 `41fa9995…27d4`).
* Its dependencies `hl7.terminology.r4` 6.0.2 and `hl7.fhir.uv.extensions.r4` 5.1.0 came from packages.fhir.org.
* The official HL7 validator (7.0.10) checked two things:
  - the `abdm_shape` Bundle, against `DocumentBundle`;
  - each resource on its own, against its NRCeS profile.
* No terminology server was used.

## Results (28 errors) by cause

| Cause | Errors | Meaning |
|---|---|---|
| References not resolvable when a resource is validated alone | 18 | Artefact of validating a resource on its own. Inside the Bundle these resolve (R4 core run: 0 errors). |
| `DocumentBundle` shape | 4 | `type` is fixed to `document`. `identifier`, `timestamp` and `meta.versionId` are required. Not implemented. |
| Raw report not exported | 3 | `DocumentReference.content.attachment.data`, `DiagnosticReport.presentedForm.data` and `contentType` are required. |
| `DiagnosticReport.resultsInterpreter` 1..1 | 1 | Requires a Practitioner or Organization who interpreted the results. |
| `DiagnosticReport.conclusion` 1..1 | 1 | Requires a clinical conclusion. |
| `Patient.identifier.type` 1..1 | 1 | Extensible binding to `ndhm-identifier-type-code`. |

The NRCeS `Observation` profile reported **no profile errors** for the text-only `code`.

* The closed slice on `Observation.code.coding` allows only LOINC and SNOMED CT. Carrying `code.text` with no coding
  is valid.
* Machine-readable test identity would still need verified LOINC codes (W13). SNOMED CT needs a licence (W07).

## Decision record DR-20B-ABDM-1

Decision: PreventVital will **not** author ABDM `DiagnosticReportRecord` documents.

Reasons:
1. `DiagnosticReportLab` requires `resultsInterpreter` and `conclusion`. PreventVital must not fabricate a clinician
   or practitioner identity. It also must not let software (or an LLM) classify or conclude on laboratory results.
   A patient-held app is not the author of a laboratory's report.
2. `presentedForm.data` and `DocumentReference.content.attachment.data` require the report itself. Sending raw
   reports out needs a separately approved privacy framework, and none exists. [LEGAL]
3. A Composition that `DocumentBundle` / `DiagnosticReportRecord` requires would need `author` and `attester`
   (mustSupport). Neither can be honestly asserted.

Preferred future path, not implemented and requiring separate authorisation:
* Act as a **receiver**, not an author.
* Accept laboratory-authored ABDM documents through a consented HIU flow.
* Preserve them unchanged, and map the Observations into the data-quality model with provenance
  `laboratory_originated`.

The `abdm_shape` output stays a structural preparation for that mapping (code.text, UCUM, dataAbsentReason,
Provenance).

## Open items (blockers)

| Item | Blocker | Owner |
|---|---|---|
| LOINC codes on Observations | 13 candidates unverified; a named human verifier is needed (W13) | clinical/terminology reviewer |
| SNOMED CT | MLDS Affiliate Licence via NRCeS not held (W07) | legal |
| `Patient.identifier.type` | Which identifier (ABHA number vs local MR) needs an ABDM onboarding decision | product + legal |
| HIU/HIP registration, consent manager, encryption (ECDH) | Not started; needs regulatory and privacy review | product + legal + security |
| Terminology-server validation | Not run (tx.fhir.org was used only for LOINC lookups) | engineering |

Nothing here is a conformance claim, a certification, or ABDM approval.
