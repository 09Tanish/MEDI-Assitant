# Medical knowledge gap analysis (Phase 18, §5, §6, §20)

**Status: the 60 % interim target is NOT met, and neither is the 80 % advanced target.** Actual coverage is
reported below. No content was fabricated to raise these numbers. Duplicates are not counted, and a dimension is
"complete" only when it meets the documented evidence criteria (`profiles.py`: a matching section of at least the
minimum length in an acquired document).

Sources of the figures:
* `knowledge/backlog/coverage_snapshot_phase18.json`
* `knowledge/backlog/gap_backlog.json`
* `preventvital/knowledge/coverage.py` (`coverage_report`)

The "before" figures were produced by the same code run on the corpus at `121300a`.

## 1. Denominators

| Denominator | Cells | Use |
|---|---|---|
| Historical: 71 conditions × 40 dimensions | 2,840 | Preserved exactly as in Phases 8/8B so results stay comparable (baseline 880 / 84 / 1,876 reproduced) |
| Current: 88 conditions × 40 dimensions | 3,520 | All conditions profiled since PR 8B |
| Not applicable (explicit, with reasons) | 7 | e.g. prostate cancer × pregnancy; dementia × children. [CLINICAL] confirm. These cells are still counted in the unweighted figure, and reported separately as "applicable" |

## 2. Unweighted and weighted coverage

**Weights** (stated, not derived from usage statistics, because none exist):
* Tier 1 = 3, Tier 2 = 2, Tier 3 = 1
* `emergency_warning_signs` × 2, `india_specific_evidence` × 1.5

| Measure | Before (121300a) | After Phase 18 |
|---|---|---|
| Current 3,520 cells: complete / partial / missing | 1,008 / 100 / 2,412 | **1,204 / 119 / 2,197** |
| Unweighted complete | 28.6 % | **34.2 %** |
| Complete or partial | 31.5 % | 37.6 % |
| Weighted complete | 30.8 % | **36.7 %** |
| Historical 2,840 cells: complete / partial / missing | 880 / 84 / 1,876 (31.0 %) | **1,036 / 99 / 1,705 (36.5 %)**, weighted 39.8 % |

**By tier (current cells, complete %)**

| Tier | Conditions | Before | After |
|---|---|---|---|
| 1: CVD, cardiac arrest, CAD, HF, arrhythmias, hypertension, diabetes, dyslipidaemia, obesity, cardiometabolic | 30 | 41.2 % | **44.9 %** |
| 2: CKD, cancer, asthma, COPD, liver, stroke, neurological, endocrine | 42 | 22.4 % | **30.8 %** |
| 3: musculoskeletal, nutrition, mental health, other | 16 | 21.4 % | **23.1 %** |

**Emergency dimensions (88 conditions)**

| Dimension | Before (complete / partial / missing) | After |
|---|---|---|
| `emergency_warning_signs` | 13 / 2 / 73 | **16 / 2 / 70** |
| `when_to_see_provider` | 12 / 2 / 74 | 12 / 2 / 74 |

## 3. Where the gains came from

These are dimensions whose complete count changed:

| Dimension | Before → after |
|---|---|
| `india_specific_evidence` | 14 → 43 |
| `procedures_devices` | 26 → 53 |
| `monitoring_follow_up` | 18 → 37 |
| `research_clinical_trials` | 10 → 28 |
| `older_adults` | 18 → 28 |
| `treatment_overview` | 72 → 81 |
| `prognosis_outlook` | 2 → 10 |
| `recovery_rehabilitation` | 11 → 18 |

## 4. Largest remaining gaps (complete conditions out of 88, after Phase 18)

| Dimension | Complete | Why it stays low |
|---|---|---|
| `risk_assessment_tools` | 3 | Risk calculators are Phase 23. Research on PCE in South Asians and on Lp(a) was acquired, but no tool is documented as usable |
| `cost_access` | 6 | Indian costing sources with a reuse licence were not found |
| `sleep_stress` | 8 | |
| `public_health_programmes` | 9 | NP-NCD modules are section-scoped, so they count only where a section names the condition |
| `summary_key_points` | 9 | |
| `weight` | 9 | |
| `health_equity` | 10 | |
| `prognosis_outlook` | 10 | |
| `physical_activity` | 11 | |
| `sex_specific` | 12 | |
| `when_to_see_provider` | 12 | **Emergency-relevant; needs patient-facing sources (MedlinePlus/NHS-type), which Phase 18 did not add** |
| `children_adolescents` | 13 | |
| `emergency_warning_signs` | 16 | |

The full per-condition backlog is in `knowledge/backlog/gap_backlog.json`.

## 5. What would be needed to reach 60 %

About 900 more complete cells (2,112 of 3,520). Phase 18 added 196 complete cells with 100 documents. The highest
yield per document came from patient-education sites that cover many dimensions per condition, and those are
already largely acquired for US federal sources. The next sources are:

1. NHS or other patient-education sources with a permitted licence (NHS website content is under the Open
   Government Licence; this needs verification).
2. Indian patient-education material with a reuse permission: MoHFW, NHM, ICMR-NIN. The NIN dietary guidelines
   were blocked.
3. Society guidelines (CSI, RSSDI, API), only with permission (406 / licence unknown in Phase 18).

None of this can be claimed until acquired and measured.
