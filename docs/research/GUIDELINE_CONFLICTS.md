# Guideline and evidence conflicts (Phase 18B, I03)

Status: **implemented and technically verified.** All 6 conflicts are unresolved and awaiting clinical review.
Nothing is resolved automatically, by rule or by any language model.

## Workflow

`preventvital/knowledge/conflicts.py` takes the numeric conflict candidates found by the Phase 18 lifecycle code
(sentences stating a threshold for the same quantity with different values) and records, for each pair of differing
statements: condition and quantity, population, geography, the statement, values and units, measurement basis,
purpose (diagnostic definition, screening or programme threshold, research case definition), evidence type,
limitations and dates. It then assigns a deterministic **explanation candidate**:

| Candidate | Meaning |
|---|---|
| `formatting_only` | same number after normalisation (not a conflict) |
| `subset_of_values` | one statement's values are a subset of the other's |
| `unit_or_measurement` | different units or measurement bases |
| `population_difference` | disjoint populations (sex, age, pregnancy) |
| `geography_difference` | disjoint geographies (for example Asian BMI cut-offs) |
| `purpose_difference` | research case definition or programme threshold vs diagnosis |
| `candidate_disagreement` | none of the above explains it: a possible genuine disagreement |

Conflict states: `detected → triaged → under_clinical_review → resolved`; a resolution needs a reviewer and one of
`applicability_difference_documented`, `genuine_disagreement_documented`, `not_a_conflict`,
`source_error_reported`, and can be reopened. Semantic similarity may be used to *find* candidates; it is never used
to resolve them.

## Effect on answers while unresolved

* The knowledge answer adds a note: "…sources state different values; this is awaiting clinical review (CONF-…), so
  no threshold is applied to any individual here."
* VITA's evidence tool refuses personalised threshold use with `unresolved_evidence_conflict`.
* General education about the condition is still answered.

## Current conflicts

| Conflict | Concept | Statement pairs | Explanation candidates |
|---|---|---|---|
| CONF-17fcac3d | BMI overweight cut-off | 30 | geography 14, subset 14, population 2 |
| CONF-2fe53151 | BMI obesity cut-off | 46 | geography 22, population 12, subset 9, **candidate disagreement 3** |
| CONF-35bec96e | hypertension threshold | 9 | geography 4, population 3, purpose 2 |
| CONF-8fc90882 | fasting glucose (diabetes) | 5 | population 5 |
| CONF-ad33fa8c | waist circumference cut-off | 57 | unit/measurement 36, subset 13, population 5, purpose 3 |
| CONF-d55be45c | HbA1c (diabetes) | 17 | population 11, geography 6 |

CONF-2fe53151's three `candidate_disagreement` pairs are new in Phase 18B: the ICMR Standard Treatment Workflow for
type 2 diabetes uses BMI ≥ 27.5 kg/m² where an Indian systematic review (pubmed_35512304) uses ≥ 25 kg/m². Both are
Indian sources, so geography does not explain it; it is routed to clinical review [CLINICAL].

## Review tasks

All 6 conflicts are tasks in the `evidence_governance` review package (assurance item type `claim`).

## Tests

`tests/knowledge/test_phase18b_governance.py`: explanation rules, state machine and reopen, restriction to threshold
questions only, answer notes, VITA abstention.
