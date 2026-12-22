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
| Risk rules / CVD models | Phase 23: one rural cohort tested models against outcomes (§5) | No urban, national or 10-year validation found |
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

## 5. Phase 23 update: models tested against outcomes in India (CR-03)

Found on 2026-12-22. The abstracts were read; the full texts were not open. This corrects the earlier statement that no Indian
cohort with outcomes had tested these models.

| Study | People | Result | Limits |
|---|---|---|---|
| Rishi Valley, rural Andhra Pradesh (PMID 38149975) | 2,333 aged 40 to 74; 102 events in 5 years | Globorisk performed best (C 0.68 laboratory, 0.69 office). WHO tools underestimated risk and the Australian score overestimated it. | One rural area; 5 years; some outcomes self-reported or by verbal autopsy |
| Rural Tamil Nadu (PMID 40633685) | 3,418 aged 30 to 64; 10 years | Lipid-based Framingham score ranked cardiovascular *deaths* reasonably (C 0.755 men, 0.734 women) | Deaths only; not the BMI version implemented here |
| First heart attacks (PMID 42470426) | 4,975 patients | 80% were not classed as high risk beforehand, and models disagreed with each other | Cases only, so it cannot show calibration |
| Asian Indian patients in California (PMID 40560603) | Subgroup of 361,778 | PREVENT ranked well (C 0.85) | US care and US residents |

What this supports:

- **Premature disease.** In a national registry of coronary disease at a young age, the mean age was 49; diabetes (44%),
  hypertension (49%), tobacco (39%) and family history (50%) were common (PMID 28460769). Most models start at age 40, so
  they miss some of this group.
- **Central obesity.** Indian guidance uses lower BMI and waist limits. No implemented risk model uses waist size.
- **Smokeless tobacco** is common in India, but none of the implemented models counts it.
- **No correction factor was added, and no model was recalibrated here.** That needs suitable cohort data.

Burden and prevalence figures are unchanged; see `INDIAN_NCD_EPIDEMIOLOGY.md`.
