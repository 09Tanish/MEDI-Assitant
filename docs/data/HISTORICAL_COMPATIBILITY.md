# Historical compatibility (Phase 20, DQ-09, DQ-12)

`compatibility.compare(a, b)` returns one of:

| Result | When |
|---|---|
| `compatible` | Same test, same unit, no method difference |
| `compatible_after_verified_conversion` | Same test, exact UCUM relation (g/dL ↔ g/L) |
| `uncertain` | Analyte-specific units, approximate name match, unit not in the registry, required method not recorded |
| `incompatible` | Different tests, qualitative vs quantitative, different dimensions, never-equivalent units, recorded specimen / fasting / assay differ |
| `insufficient_information` | Unknown identity, missing value or unit |

Each result has a reason code.

## Trends

`compatibility.series` builds My Trends. It plots one unit, converts only exact relations, and lists every other
point with its reason (`unit_conversion_not_verified`, `censored_value`, `missing_sample_date`,
`duplicate_record`, `conflicting_records`, …). Points are never joined across incompatible units. Each point keeps
the range printed on its own report; no current interval is applied to old results. A change is arithmetic only and
is never labelled improvement or deterioration.

## Methods (DQ-12)

Method fields are preserved, never inferred. Laboratory extraction does not capture assay or specimen, so lab results
have `method.status = not_recorded`; a rule requiring a method therefore gets `uncertain` (benchmark K08).
