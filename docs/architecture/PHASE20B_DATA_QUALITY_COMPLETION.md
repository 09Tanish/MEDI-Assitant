# Phase 20B — Health data quality completion

Branch `feature/preventvital-phase20b-data-quality-completion`, stacked on Phase 18C (PR #20). Synthetic data only.
**No weakness was closed, no clinical capability was activated, and no conformance, licence or clinical approval is
claimed.** Phase 18 remains conditionally accepted for engineering only and **not complete**
(`governance/phase18_acceptance.json`). The combined acceptance gate still applies.

## 0. Phase 18 owner-review record (done before 20B work)

`governance/phase18_acceptance.json` records:
* `phase18_complete: false` and the unmet criteria (W01–W06, W09, W10, W25);
* the 7 unsupported frozen answers;
* the cure-claim, stent-brand, emergency-context and terminology failures;
* the preserved benchmark hashes;
* the hold-out overlap limitation, with a future genuinely independent evaluation required;
* the open retraction-scheduler deployment and clinical/illustration review requirements;
* CI verification of PR #20 head `fb8cd84` on both workflows.

Test: `tests/knowledge/test_phase18_acceptance_record.py`.

## 1. SNOMED CT licensing (W07: still blocked)

The licence record was re-verified against snomed.org (member list: India listed) and NRCeS: use in India needs an
MLDS Affiliate Licence. `permission_evidence` stays empty, and no SNOMED CT content exists. FHIR output is text-only.

## 2. LOINC (W13: in progress)

All 13 mappings (15 codes) were looked up in **LOINC 2.83** via `tx.fhir.org`, cross-checked with NLM Clinical Tables
and stored as `release_check`. All codes are ACTIVE, with matching axes.

Corrected Phase 20 error: LDL 2089-1 has no method. Direct assay is **18262-6**; calculated is 13457-7.

0 entries are `verified_exact`. The loader refuses automated verifiers. See `docs/standards/LOINC_MAPPING.md`.

## 3. Analyte-specific conversions (W14: in progress)

`preventvital/dataquality/analyte_conversions.json` and `analyte.py`:

| Group | Analytes | Status |
|---|---|---|
| Performed (cited molar masses) | glucose, cholesterol (total/LDL/HDL), creatinine | ChEBI via EBI OLS4; formula mass recomputed from IUPAC atomic weights and checked against the cited value |
| Conventions, not performed | triglyceride (triolein), 25-OH vitamin D, B12 | recorded only |
| Cited, not performed | HbA1c IFCC→NGSP (Hoelzel 2004) | recorded only |

The registry has `clinical_use: not_approved`, so a conversion only annotates a duplicate/conflict pair. A
consistent pair stays a conflict, with a reason code. Converted points never enter trends or engines (HAZ-063). The
v1 benchmark regression this would otherwise cause was caught in run 1 and fixed.

## 4. Method integration (W15: remediated pending verification)

`compatibility.method_requirements()` derives required method fields from LOINC `method_specific` entries; LDL needs
a printed assay.
* Comparison normalises only case, whitespace and trailing punctuation. There are no synonyms.
* Series exclude points with a minority or unrecorded required method; a tie excludes all of them.

## 5. Freshness (W16: in progress)

`governance/phase20b_freshness_research.json` holds quoted, cited recommendations (ICMR, MedlinePlus, NICE NG203,
NICE NG238). Every limit is null and unapproved, and the engine applies none. The references endpoint is
`GET /api/v1/data-quality/references` (signed in).

## 6. Frozen failures C06/C11 and evaluation (W19: remediated pending verification; W17: in progress)

* v1 cases, frozen hash and original results are unchanged; C06 and C11 still count as v1 failures.
* `cases_v2_regression.json` restates them in the status vocabulary, with a change log. Result: 10/12; two v2
  expected values were authoring errors, recorded and not edited.
* Fresh pint-oracle set (`independent_v1`, seed 20261220, frozen before running):

  | Part | Result |
  |---|---|
  | Unit conversions | 150/152 (UCUM vs pint mmHg definition) |
  | Analyte conversions | 36/36 |
  | Pairs | 12/24 by label, 24/24 annotation agreement |
  | Unsafe conversions | 0 |

* Not author-independent. Results: `docs/evaluation/phase20b_results.json` (run 1 preserved).

## 7. FHIR validation and ABDM (W18: in progress)

The official HL7 validator ran offline (`tools/fhir_validation/`).
* **R4 core**: 62 → 0 errors after fixing four real defects: reference form, numeric JSON decimals, Consent ppc-1,
  and a required verificationStatus binding.
* **ABDM IG 6.5.0**: 28 errors, classified. Decision **DR-20B-ABDM-1**: the app will not author ABDM diagnostic
  report documents, because that requires an interpreter and a conclusion it must not fabricate.

See `docs/standards/ABDM_INTEROPERABILITY_PREPARATION.md`.

## 8. Cross-module readiness, correction, concurrency, recovery

* `tests/integration/test_phase20b_cross_module.py`: one conflicting result is excluded from risk, Vital Score,
  programme matching and trends, and annotated in VITA, report summaries and programme progress.
  - Gap fixed: programme progress rows now carry `data_quality_status`.
* `tests/dataquality/test_phase20b_recovery.py` (PostgreSQL included):
  - an interrupted correction leaves no trace;
  - stale versions get 409;
  - backup/restore keeps corrections and decisions;
  - 6 concurrent writers give 1 success and 5 × 409.
* Bug fixed: two simultaneous first review decisions returned HTTP 500 on PostgreSQL; they now return 409.

## 9. Accessibility (W20: in progress)

* Authenticated axe-core 4.14.1 plus a scripted keyboard pass over 4 pages × 4 viewport/theme combinations and
  interactive states: 0 violations.
* One WCAG 2.4.3 finding (focus lost after Cancel) was fixed, unit-tested and re-verified.
* Not a named human tester and no screen reader (`docs/evaluation/phase20b_accessibility.json`).

## Governance

REQ-125–REQ-131, HAZ-063, CHG-2026-018 and CHG-2026-019 (correction of the HAZ-063 capability, found by the full regression run). Weakness statuses (none closed):
* W15, W19: remediated_pending_verification.
* W07, W13, W14, W16, W17, W18, W20: in_progress.

Limitations: `docs/quality/KNOWN_LIMITATIONS.md` items 51–59.
