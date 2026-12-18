# Data readiness policy (Phase 20, DQ-13)

Code: `preventvital/dataquality/readiness.py` (`dq-readiness-1.0.0`).

**Readiness decides only whether a confirmed record can be relied on by one operation. It never approves a clinical
method, never overrides a clinical release gate, and never filters emergency or critical notices.**

| Operation | Behaviour | Needs a verified unit relation to the configured unit? |
|---|---|---|
| `lab_interpretation` | annotate only (one result vs the range printed on its own report) | no |
| `vital_score` | filter | yes |
| `health_risk` | filter (critical notices use all inputs, unfiltered) | yes |
| `preventive_programs` | filter (notices unfiltered) | yes |
| `vita_context` | annotate (records shown with a data-quality limitation) | no |
| `patient_analytics` | report statistics annotated; counts unchanged | no |
| `trend_chart` | filter (see `compatibility.series`) | exact conversions only |

Reason codes: `eligible`, `missing_observation`, `unconfirmed`, `unknown_test_identity`,
`unverified_unit_conversion`, `incompatible_method`, `conflicting_records`, `duplicate_record`,
`excluded_by_user_review`, `insufficient_provenance`, `missing_consent`, `missing_clinical_approval`.

Rules:

1. Unconfirmed results never reach an engine (unchanged existing behaviour: engines read `labs.confirmed_history`).
2. Duplicates count once; the kept copy is the earliest confirmed unless the patient chose another.
3. Unresolved conflicts are excluded from filtering operations; nothing is averaged.
4. A unit whose conversion to the configured unit is analyte-specific is excluded from scoring operations
   (`unverified_unit_conversion`), even though the catalogue stores a factor.
5. Consent and clinical approval stay with the existing gates (consent service, release gates, configuration
   approval); readiness reports them, it does not grant them.
6. Emergency detection is independent of this package and runs first.
7. Every engine record stores the readiness report (`data_quality`) so an excluded input is explainable.

Benchmark: 14 readiness cases, 0 ineligible rows passed as eligible.
