# Medical evidence quality classification (Phase 18B, I01)

Status: **implemented and technically verified; not clinically validated.** No source has been appraised.

## What it is

`preventvital/knowledge/evidence_quality.py` gives every acquired source a transparent, rule-based classification
record. The classification is versioned (`evidence-classification-1.0`) and committed as
`knowledge/evidence/evidence_classification.json`, rebuilt by `tools/evidence_intelligence.py build` (`--check` in CI).

Each record holds:

| Field | Meaning | Where it comes from |
|---|---|---|
| `evidence_type`, `design_family` | study design (guideline, systematic review, observational study, patient education, …) | the source register's `study_type`, mapped by a fixed table; `design_basis` names the rule used |
| `authority` | publishing organisation and the kind of authority | register organisation, fixed table |
| `publication_date`, `age_years`, `currency_flag` | age, and a currency flag for guidelines older than 5 years | register |
| `population`, `geography` | as recorded at acquisition | register |
| `licensing_status`, `permitted_use` | licence and the retrieval uses it permits | register licence and audience |
| `clinical_review_status` | our review status | review workflow only (all `not_clinically_reviewed`) |
| `appraisal` | empty GRADE / AGREE II / risk-of-bias slots | left empty until a qualified reviewer completes them |
| `source_reported_grade` | the source's own grading, when it states one | not extracted automatically (null) |
| `limitations` | fixed caveats per evidence type | rule table |

## What it deliberately does not do

* **No universal quality score.** GRADE certainty and AGREE II quality are judgements made per outcome and per
  guideline by trained appraisers. Inventing a number would look authoritative and mean nothing. The appraisal slots
  stay empty.
* **Authority never overrides eligibility.** Organisation is recorded, but it never changes the evidence type and
  never makes a source eligible. Eligibility (`eligibility.py`) is decided by licence and permitted use, lifecycle
  state (retirement, quarantine for retraction, withdrawal or integrity failure), guideline version state and
  clinical-review status. A WHO page with a blocked licence is excluded like any other.
* **No clinical approval.** `clinical_review_status` comes only from the review workflow.

## Current figures (generated, see the dashboard)

972 register records; 931 acquired; 928 eligible for retrieval. Exclusions: 41 classification (not acquired,
metadata only or blocked licence), 2 guideline versions awaiting approval (RBSK diabetes in children, ICMR gastric
cancer consensus), 1 retired. Evidence types of the register: patient education 772, clinical practice guideline 48,
observational 40, fact sheet 20, narrative review 19, systematic review 11 (+3 with meta-analysis), modelling 11,
programme guidance 3, risk-model study 3, expert consensus 1, unverified/excluded 41. India or South Asia: 115 records.

## Tests

`tests/knowledge/test_phase18b_governance.py`: classification rules, authority cannot override licence or audience,
committed classification matches a rebuild, eligibility exclusion and fail-closed behaviour.

## Limitations

Evidence type is a design label, not a quality grade. Study type in the register was assigned at acquisition from
the publication metadata and has not been checked by a methodologist [CLINICAL].
