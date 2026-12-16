# NCD evidence expansion (PR 8B, Priority 3)

Status: patient education and research text acquired under permitted licences. **Pending clinical review.** No
screening threshold, eligibility rule or risk model was added or activated.

## Acquired

| Area | Sources |
|---|---|
| Diabetes | NIDDK diabetes (24 pages: types, prediabetes, gestational diabetes, low blood sugar, complications, managing diabetes); Indian prediabetes and diabetes care-cascade studies (NFHS, LASI) |
| Kidney | NIDDK kidney disease (21 pages: CKD, tests, diet, kidney failure, high BP and kidney); SEEK India, CKD of unknown aetiology, South Asia CKD review |
| Liver and digestive | NIDDK liver disease (16: NAFLD/MASLD, cirrhosis, hepatitis), digestive (10); MedlinePlus hepatitis B and C, pancreatitis |
| Weight and metabolic | NIDDK weight management (6); NHLBI overweight/obesity (8), metabolic syndrome (6) |
| Respiratory | NHLBI asthma, COPD, bronchiectasis, interstitial lung disease, IPF, sleep apnoea; Indian COPD meta-analysis; GBD India chronic respiratory disease |
| Cancer | MedlinePlus bladder, kidney, uterine cancer, brain tumours, myeloma; India 43-registry study, GBD India cancer, cancer DALYs |
| Neurological | NHLBI stroke (7); MedlinePlus haemorrhagic stroke, stroke rehabilitation; Indian stroke systematic review |
| Haematology | NHLBI anaemia, sickle cell disease, thalassaemia; MedlinePlus thalassaemia |
| Mental health | MedlinePlus bipolar disorder, schizophrenia, mental disorders, teen depression. The Tele-MANAS 14416 crisis path is unchanged. |
| Lifestyle | NHLBI heart-healthy living (10), sleep deprivation; MedlinePlus inactive lifestyle, e-cigarettes, potassium |
| Infectious NCD risk | MedlinePlus tuberculosis |
| Musculoskeletal | MedlinePlus gout, arthritis, fibromyalgia |

## Risk models: documented, never activated

`CVD_RISK_MODELS.md` was regenerated. It now includes:
* WHO non-lab chart use in older Indian adults (`pubmed_39301516`);
* geographic variation of CVD risk across 797,540 Indian adults (`pubmed_29920517`);
* cost-effectiveness of WHO-chart-based management in India (`pubmed_37624838`);
* WHO/ISH chart validation in Sri Lanka (`pubmed_34097699`).

No model is implemented. None feeds the Vital Score (PR 5), the Health Risk Engine (PR 6) or programme matching
(PR 7). Implementing one would need coefficients under a usable licence, validation for the target Indian
population, and clinician approval through PR 6 governance **[CLINICAL][LEGAL]**.

## Conflicts between sources

When cited passages give different figures for a similar statement, `answer.evidence_notes` adds a "Sources
differ" note naming the organisations, e.g. NHLBI versus an Indian survey on a prevalence figure. It never
averages or chooses between them. The test is `test_conflicting_figures_are_reported_not_merged`. Answers
citing research articles also carry "Figures from research studies describe the population that was studied ...
not anyone's individual risk", and sources from 2015 or earlier carry an "older source" note.

## Gaps [CLINICAL]

See `MEDICAL_COVERAGE_GAP_ANALYSIS.md`. NCD prevention dimensions (physical activity, weight, sleep/stress,
tobacco/alcohol) are still missing for most conditions. Indian screening pathways cannot be described from a
guideline, because NP-NCD text could not be acquired.
