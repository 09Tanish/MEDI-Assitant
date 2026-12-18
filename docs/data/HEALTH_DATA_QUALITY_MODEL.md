# Health data quality model (Phase 20, DQ-01, DQ-02, DQ-08)

Code: `preventvital/dataquality/model.py` (`dq-model-1.0.0`). Data quality describes whether a record is complete,
consistent and confirmed. It is **not** a health status and never compares a value with a clinical limit.

## Normalized observation (`lab_view`, `health_view`)

| Block | Content |
|---|---|
| `original` | Name, value, unit, printed reference text and flag **as extracted**, source document id, page, extraction method. Never overwritten. |
| `current` | The value the patient confirmed, or the latest amendment. |
| `identity` | `test_id`, catalogue LOINC (unverified), mapping method and confidence, `loinc_mapping_category`. |
| `provenance` | Sources in order, primary source, verification statement, `clinically_verified: false` (always). |
| `dates` | sample, measurement, report, entry, confirmation, correction: kept separately; unknown stays `null`. |
| `method` | assay, specimen, fasting status, device, position, site, context, collection time; `not_recorded` when absent. |
| `correction_history` | Pre-confirmation revisions and post-confirmation amendments (actor, time, reason, version). |
| `transformations` | Each with id, version, method, original, result and evidence; the catalogue's analyte conversion is listed as `stored_not_relied_on`. |
| `validation` | Status and reason codes (below). |

## Validation statuses (technical only)

`valid`, `invalid_format`, `incomplete`, `unsupported`, `unconfirmed`, `ambiguous`; `conflicting` is set by the
conflict detector. Order: unconfirmed first, then missing or not measured value, unreadable value, missing date or
unit, unknown identity or unit, ambiguous decimal comma or approximate name match. A value of 900 mg/dL, 0 or −3 is
`valid`: the benchmark checks 13 valid cases with 0 false rejections (`docs/evaluation/PHASE20_DATA_QUALITY_EVALUATION.md`).

## Value kinds

`quantitative`, `censored` (`<`, `>`, `≤`, `≥`), `qualitative` (Negative, Positive, `++` …, kept as text, never
converted to numbers), `not_measured` (not done, NA), `missing`, `invalid`. Printed decimals are kept as text.

## Missing states (DQ-08)

`not_recorded`, `not_measured`, `not_supplied`, `unknown`, `not_applicable`, `unconfirmed`, `not_authorized`,
`deleted_or_unavailable`, `pending_clinical_approval`. No zero substitution, no population fill, no imputation.
`not_authorized` uses one text for every reason, so it does not reveal whether a record exists.

## Freshness (DQ-10)

`freshness()` returns the age in days and its basis. Date-only sample dates carry `day_timezone_unknown` precision
and are "in the future" only when they are after today's date in every timezone (UTC+14). Naive timestamps are
`timezone_unknown`. `too_old` is `null` unless an **approved** consuming configuration supplies a recency rule.
