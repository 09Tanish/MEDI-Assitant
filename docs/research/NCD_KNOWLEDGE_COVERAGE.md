# NCD knowledge coverage (Phase 18, §6, §20)

Each figure is the number of the 40 knowledge dimensions with **complete** evidence. Partial cells are not counted,
and the evidence criteria are unchanged since PR 8. "Before" is the corpus at `121300a`; "after" is the Phase 18
corpus. Totals and weighting are in `MEDICAL_KNOWLEDGE_GAP_ANALYSIS.md`. Tier 1 conditions are listed in
`CARDIOVASCULAR_EVIDENCE_REVIEW.md` §2.

**No condition has full coverage.** Coverage measures retrievable evidence, not clinical validation: every document
is pending review.

## Tier 2: CKD, cancer, asthma, COPD, liver, stroke, neurological, endocrine (42 conditions)

| Condition | Before | After | Condition | Before | After |
|---|---|---|---|---|---|
| asthma | 20 | 23 | lung_cancer | 13 | 21 |
| copd | 23 | 24 | oral_cancer | 9 | 20 |
| chronic_kidney_disease | 29 | 29 | breast_cancer | 17 | 20 |
| stroke | 19 | 19 | cervical_cancer | 14 | 19 |
| fatty_liver_disease | 13 | 16 | colorectal_cancer | 13 | 23 |
| cirrhosis | 10 | 10 | prostate_cancer | 13 | 20 |
| liver_disease | 10 | 11 | blood_cancers | 5 | 19 |
| hepatitis_b_c | 15 | 15 | multiple_myeloma | 0 | 15 |
| dementia | 10 | 12 | kidney_cancer | 0 | 12 |
| epilepsy | 0 | 4 | skin_cancer | 9 | 16 |
| migraine | 6 | 7 | ovarian_cancer | 10 | 13 |
| parkinsons_disease | 0 | 0 | stomach_cancer | 3 | 8 |
| multiple_sclerosis | 6 | 6 | esophageal_cancer | 0 | 7 |
| peripheral_neuropathy | 6 | 6 | thyroid_cancer | 4 | 7 |
| sleep_apnea | 14 | 15 | uterine_cancer | 4 | 7 |
| hypothyroidism | 11 | 13 | liver_cancer | 3 | 5 |
| hyperthyroidism | 9 | 9 | bladder_cancer | 0 | 4 |
| adrenal_disorders | 6 | 6 | pancreatic_cancer | 0 | 3 |
| pituitary_disorders | 0 | 0 | interstitial_lung_disease | 13 | 13 |
| pcos | 6 | 6 | bronchiectasis | 9 | 9 |
| kidney_stones | 13 | 13 | pancreatitis | 12 | 12 |

## Tier 3: musculoskeletal, nutrition, mental health, other (16 conditions)

| Condition | Before | After | Condition | Before | After |
|---|---|---|---|---|---|
| anemia | 18 | 18 | haemoglobinopathies | 22 | 23 |
| anxiety | 6 | 8 | insomnia | 11 | 11 |
| depression | 11 | 13 | lupus | 8 | 8 |
| back_pain | 0 | 2 | malnutrition | 7 | 7 |
| osteoarthritis | 6 | 8 | rheumatoid_arthritis | 8 | 8 |
| osteoporosis | 7 | 9 | serious_mental_illness | 5 | 5 |
| gout | 6 | 6 | tuberculosis | 9 | 9 |
| celiac_disease | 13 | 13 | psoriasis | 0 | 0 |

## Notes

* **Cancer** gained most: 24 NCI PDQ patient pages (public domain) plus 10 ICMR cancer consensus documents and
  workflows (clinician audience).
* **Section scope.** The NHM NP-NCD modules cover many conditions in one PDF, so they are section-scoped: a section
  counts for a condition only if its heading or opening text names that condition.
* **Zero-coverage conditions remain:** parkinsons_disease, pituitary_disorders, psoriasis.
* **Clinician-audience sources** (ICMR STWs and guidelines) count toward coverage, because the evidence exists in
  the corpus. They are **withheld from patient-facing retrieval**. Patient-facing coverage is therefore lower than
  these figures for the conditions where ICMR documents provided the only complete evidence.
