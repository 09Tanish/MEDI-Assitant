# Indian population evidence and applicability (Phase 9B)

Status key: **[VERIFIED]** checked here · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]** · **[CLINICAL]/[LEGAL]**.

This document asks one question for every PreventVital function: **is there evidence that it applies to adults in
India, and which subgroups are not covered?** The underlying sources are the acquired PR 8/8B corpus
(`docs/research/INDIAN_NCD_EPIDEMIOLOGY.md`, `INDIAN_MEDICAL_EVIDENCE.md`) and the dataset registry
(`MEDICAL_DATASET_REGISTRY.md`). No new figure is introduced here; every number below is quoted from a source
already in the repository.

## 1. What the evidence base covers [VERIFIED]

| Evidence | Type | What it supports | What it cannot support |
|---|---|---|---|
| GBD India CVD 1990–2016 (PMID 30219317) | Burden estimates | Population context (e.g., 23.8 million prevalent IHD cases in 2016, 95% UI 22.6–25.0) | Any individual's risk |
| National NCD Monitoring Survey 2017–18 (PMID 33651825) | National cross-section, STEPS-based | Risk-factor prevalence context | Outcomes, model validation |
| ICMR-INDIAB-17 (PMID 37301218) | National cross-section | Metabolic NCD prevalence context (metadata only; licence) | Text reuse; model validation |
| NFHS-5 analyses (acquired CC BY articles) | Household survey | Diabetes/hypertension awareness-treatment-control context | Outcomes |
| LASI analyses (PMID 35021187 cohort profile) | Ageing cohort | Older-adult multimorbidity context | Under-45s |
| India Hypertension Control Initiative (PMID 35945426) | Programme evaluation | Programme context | Drug protocol (medication content is blocked) |
| Framingham recalibration, urban India (PMID 32518840) | Model recalibration | Evidence that uncalibrated Western models are a concern | A validated Indian model |
| WHO CVD risk charts, South Asia (PMID 31488387) | Regional recalibration | Candidate model (`CVD_MODEL_VALIDATION_PLAN.md`) | Local validation |

## 2. Applicability by capability

| Capability | Indian applicability evidence | Gap |
|---|---|---|
| Knowledge answers | Corpus mostly US federal patient education plus CC BY Indian studies; answers flag non-Indian sources when a question asks about India (PR 8) | Indian guidelines (MoHFW, ICMR, RSSDI) not acquired — sites blocked or licence-restricted **[LEGAL]** |
| Emergency signposting | 112 and Tele-MANAS 14416 numbers; Hindi/Telugu cues | No other Indian languages; no native-speaker review **[UNAVAILABLE]** |
| Lab extraction | Synthetic layouts modelled on common Indian report formats (scientific-notation units such as `x10^3/uL`, decimal commas, unit spelling variants) | No real Indian lab reports tested **[UNAVAILABLE]** |
| Vital Score / LE8 | LE8 derived in US data | South Asian BMI/waist cut-offs; diet questionnaire not adapted **[CLINICAL]** |
| Risk rules / CVD models | WHO South Asia recalibration only | No external validation in an Indian cohort with outcomes **[UNAVAILABLE]** |
| Program matching | — | NPNCD operational guidelines not acquired **[UNAVAILABLE]** |

## 3. Subgroups and special populations [PROPOSED handling]

| Group | Current handling | Rationale |
|---|---|---|
| Pregnancy | Excluded from personalised output; rule populations can exclude pregnancy (PR 4 schema) | Reference ranges and risks differ |
| Children and adolescents | Excluded from personalised output | Different ranges, consent |
| Older adults (≥ 70) | No specific handling; many models (e.g., SCORE2 vs SCORE2-OP) split by age | Needs committee decision **[CLINICAL]** |
| Multimorbidity (diabetes + CKD + CVD) | Rules evaluate conditions independently; no interaction logic | Combined advice risks contradiction; programme matching excludes conflicting conditions unless configured **[CLINICAL]** |
| CKD | eGFR is not calculated (no approved equation; PR 4) | Equation choice for Indian adults pending **[CLINICAL]** |
| Rural / low literacy users | Text-only English answers | Usability study P-05 to include rural participants |
| Smokeless tobacco users | PR 9 tobacco field records type | LE8 nicotine definition does not cover it explicitly |

## 4. Gaps that block any Indian-specific claim [UNAVAILABLE]

1. An Indian cohort with baseline risk factors and long-term outcomes accessible to the project.
2. Current Indian clinical guidelines in the knowledge base under a licence that allows reuse.
3. Evidence from real Indian lab reports and real Indian user messages (synthetic only so far).
4. Regional-language evaluation beyond Hindi and Telugu emergency cues.

Until these exist, PreventVital may say that it *uses* Indian population context; it may not say that any
personalised output is *validated for Indian adults*.
