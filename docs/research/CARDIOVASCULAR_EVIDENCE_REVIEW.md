# Cardiovascular evidence review (Phase 18, §6–§7)

Status: research evidence acquired and indexed, **pending clinical review**.

* **No new risk calculator is activated.** Risk calculators are Phase 23.
* Population figures describe the people who were studied, not an individual's risk.
* Nothing in this review is a recommendation.

## 1. What was added

| Topic | Source (corpus doc_key) | Type | Licence | Audience |
|---|---|---|---|---|
| Hypertension in adults (May 2026) | `icmr/stw/hypertension_adults` | National treatment workflow | reuse_permitted | clinician |
| Atrial fibrillation | `icmr/stw/atrial_fibrillation` | National treatment workflow | reuse_permitted | clinician |
| Heart failure ("a breathless patient") | `icmr/stw/heart_failure` | National treatment workflow | reuse_permitted | clinician |
| Paediatric heart failure | `icmr/stw/paediatric_heart_failure` | National treatment workflow | reuse_permitted | clinician |
| Unstable angina / NSTEMI; STEMI; stable angina | `icmr/stw/ua_nstemi`, `icmr/stw/stemi`, `icmr/stw/stable_angina` | National treatment workflow | reuse_permitted | clinician |
| Bradyarrhythmias | `icmr/stw/bradyarrhythmia` | National treatment workflow | reuse_permitted | clinician |
| Surgery for CAD | `icmr/stw/surgery_cad` | National treatment workflow | reuse_permitted | clinician |
| Chronic limb ischaemia; acute aortic syndrome | `icmr/stw/chronic_limb_ischaemia`, `icmr/stw/acute_aortic_syndrome` | National treatment workflow | reuse_permitted | clinician |
| Acute rheumatic fever | `icmr/stw/acute_rheumatic_fever` | National treatment workflow | reuse_permitted | clinician |
| T2DM, T1DM, DKA, diabetic foot, diabetic retinopathy, hypothyroidism, hyponatraemia, CKD, stroke | `icmr/stw/*` | National treatment workflow | reuse_permitted | clinician |
| ICMR T2DM guidelines 2018; T1DM guidelines | `icmr/guideline/t2dm_guidelines_2018`, `icmr/guideline/t1dm_guidelines` | National guideline | reuse_permitted | clinician |
| Lp(a) and CVD outcomes (systematic review) | `pmc/pmc4869344` | Systematic review | CC BY | research |
| Lp(a) and CAD in a South Asian population | `pmc/pmc9064091` | Observational | CC BY | research |
| Lp(a) thresholds across populations | `pmc/pmc13656649` | Review | CC BY | research |
| Lipids and apoB in Asian Indians vs Americans | `pmc/pmc7824978` | Cross-sectional comparison | CC BY | research |
| Dyslipidaemia in India (national prevalence, awareness, control) | `pmc/pmc9213429` | National survey | CC BY | research |
| Dyslipidaemia and CV risk in South Asians; adequacy of lipid guidelines | `pmc/pmc13156729`, `pmc/pmc13651774` | Reviews | CC BY | research |
| Pooled cohort equations in South Asians | `pmc/pmc9789536` | Cohort validation | CC BY | research |
| South Asian atrial fibrillation phenotypes | `pmc/pmc11609390` | Cohort | CC BY | research |
| Cardiomyopathies overview | `pmc/pmc8303989` | Review | CC BY | research |
| Premature CAD in women | `pmc/pmc12862870` | Review | CC BY | research |
| Cardiac rehabilitation in India (ICCPR); WHF roadmap adoption | `pmc/pmc7218762`, `pmc/pmc13378420` | Survey; implementation | CC BY | research |
| Smokeless tobacco and CV outcomes; hypertension risk | `pmc/pmc11731180`, `pmc/pmc5614917`, `pmc/pmc4538761` | Cohorts; burden analysis | CC BY | research |
| Uncontrolled hypertension in India | `pmc/pmc11741589` | National survey | CC BY | research |
| Liver, visceral and subcutaneous fat in South Asians | `pmc/pmc9729139` | Imaging cohort | CC BY | research |

## 2. Tier 1 coverage (complete dimensions out of 40)

| Condition | Before | After | Condition | Before | After |
|---|---|---|---|---|---|
| coronary_artery_disease | 32 | 37 | hypertension | 32 | 32 |
| heart_attack | 19 | 21 | obesity | 32 | 32 |
| heart_failure | 16 | 19 | type_2_diabetes | 26 | 29 |
| atrial_fibrillation | 20 | 22 | type_1_diabetes | 17 | 25 |
| arrhythmia | 23 | 24 | diabetes_complications | 25 | 27 |
| cardiac_arrest | 28 | 29 | dyslipidemia | 19 | 24 |
| cardiomyopathy | 19 | 20 | familial_hypercholesterolaemia | 2 | 2 |
| inherited_arrhythmias | 8 | 9 | metabolic_syndrome | 11 | 12 |
| conduction_disorders | 8 | 10 | prediabetes | 16 | 16 |
| aortic_disease | 13 | 17 | gestational_diabetes | 14 | 14 |
| peripheral_arterial_disease | 19 | 21 | hypoglycemia | 5 | 5 |
| rheumatic_heart_disease | 1 | 3 | hypotension | 4 | 4 |
| valvular_heart_disease | 18 | 18 | myocarditis | 11 | 11 |
| congenital_heart_disease | 16 | 16 | pericarditis | 11 | 11 |
| pulmonary_hypertension | 13 | 13 | venous_thromboembolism | 16 | 16 |

Tier 1 overall: **41.2 % → 44.9 %** complete. Hypertension and obesity did not change: ICMR's hypertension STW
covers dimensions that were already complete.

## 3. Frameworks researched, not activated (§7)

* **Pooled cohort equations in South Asians** (`pmc/pmc9789536`). The paper reports how the PCE performed in a
  South Asian cohort. PreventVital does **not** compute PCE, WHO charts or any other risk score, and nothing here
  calibrates one. A clinical-methodology review in Phase 23 must decide whether any calculator is appropriate.
* **Lp(a) and apoB** (`pmc/pmc4869344`, `pmc9064091`, `pmc13656649`, `pmc7824978`). These are education-only. The
  operational laboratory catalogue was **not** expanded (§14). No Lp(a) or apoB threshold was added, and no
  interpretation rule exists for them.
* **Asian BMI and waist cut-offs.** The corpus holds both international and Asian values. The difference is a
  queued conflict for clinical review (`EVIDENCE_LIFECYCLE.md` §5); it is not a rule.

## 4. Applicability notes for reviewers

* The ICMR STWs are written for doctors. They name medicines and doses, so they are withheld from patient answers
  (HAZ-042).
* US federal pages describe US practice: 911, US statistics and US screening programmes. The ICMR hypertension
  threshold (140/90) and the US threshold (130/80) are both present, and the difference is queued for review.
* Research cohorts are specific to their places and years.
