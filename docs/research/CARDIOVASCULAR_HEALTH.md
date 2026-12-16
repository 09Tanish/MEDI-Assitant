# Cardiovascular health — research summary (PR 8)

**Status:** corpus documentation. Not clinical guidance.

## Coverage

The cardiovascular category (29 documents) holds MedlinePlus topic pages (heart diseases, coronary artery disease, atherosclerosis, heart attack, chest pain, heart failure, arrhythmia, atrial fibrillation, heart valve diseases, cardiomyopathy, congenital heart defects, endocarditis, pericardial disorders, pulmonary hypertension, aortic aneurysm, peripheral arterial disease, pacemakers and ICDs, heart health tests, cardiac rehabilitation, heart disease in women), CDC heart disease pages, a WHO CVD fact-sheet summary, and guideline records (metadata only). See the source table below and the condition rows in `DISEASE_COVERAGE_MATRIX.md`.

Examples of what the sources state (quoted):
- "A heart attack, also called a myocardial infarction, happens when a part of the heart muscle doesn't get enough blood." (CDC, `cdc_heart_disease_about_heart_attack`)
- "Sudden cardiac arrest (SCA) is a condition in which the heart suddenly stops beating." … "A heart attack is different from an SCA." (MedlinePlus, `medlineplus_topic_suddencardiacarrest`)
- "Most arrhythmias result from problems in the electrical system of the heart." (MedlinePlus, `medlineplus_topic_pacemakersandimplantabledefibrillators`)

## Confusion pairs handled at retrieval and answer time

heart attack vs cardiac arrest; heart failure vs cardiac arrest; cardiac arrest vs sudden cardiac death; stroke vs heart attack. Comparison questions are decomposed so both subjects are retrieved (measured in `tests/knowledge/test_pr8_retrieval.py` and the evaluation's confusion questions).

## Investigations

MedlinePlus test pages for electrocardiogram, echocardiography, stress tests, troponin and natriuretic peptides (BNP/NT-proBNP) and the "heart health tests" topic are present as patient education; no cardiac catheterisation page was acquired. PreventVital does **not** recommend tests: "never recommend every test for everyone" is enforced by the answer layer's refusal of personal recommendations, and no test schedule is generated. [CLINICAL]

## Diagrams

Three original schematic SVGs (`static/diagrams/`): chambers and blood flow, the electrical system, heart attack vs cardiac arrest. CC0, attributed to the project, **pending clinical review**, explicitly not for diagnosis. Wording on the comparison diagram is limited to sentences in the CDC and MedlinePlus pages above.

## Gaps

- Rheumatic heart disease: no dedicated source (mentions only). Indian cardiology society guidance: not acquired.
- Guideline recommendations (ESC, ACC/AHA heart failure) are metadata only. [LEGAL]

## Sources

<!-- sources: cardiovascular,hypertension -->
| Source | Organisation | Date | Type | Geography | Population | Licence status | Acquisition |
|---|---|---|---|---|---|---|---|
| [ACC guidelines](https://www.acc.org/) | American College of Cardiology | — | not_acquired | united_states | general | blocked_licence | blocked |
| [2019 ACC/AHA Guideline on the Primary Prevention of Cardiovascular Disease: A Report of the American College of Cardiology/American Heart Association Task Force on Clinical Practice Guidelines](https://pubmed.ncbi.nlm.nih.gov/30879355/) | Circulation | 2019-09-10 | clinical_practice_guideline | united_states | adults | metadata_only | metadata_only |
| [2022 AHA/ACC/HFSA Guideline for the Management of Heart Failure: A Report of the American College of Cardiology/American Heart Association Joint Committee on Clinical Practice Guidelines](https://pubmed.ncbi.nlm.nih.gov/35363499/) | Circulation | 2022-05-03 | clinical_practice_guideline | united_states | adults | metadata_only | metadata_only |
| [ESC clinical practice guidelines](https://www.escardio.org/) | European Society of Cardiology | — | not_acquired | europe | general | blocked_licence | blocked |
| [2021 ESC Guidelines on cardiovascular disease prevention in clinical practice](https://pubmed.ncbi.nlm.nih.gov/34458905/) | European heart journal | 2021-09-07 | clinical_practice_guideline | europe | adults | metadata_only | metadata_only |
| [Aortic Aneurysm](https://medlineplus.gov/aorticaneurysm.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Arrhythmia](https://medlineplus.gov/arrhythmia.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Atherosclerosis](https://medlineplus.gov/atherosclerosis.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Atrial Fibrillation](https://medlineplus.gov/atrialfibrillation.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Cardiac Rehabilitation](https://medlineplus.gov/cardiacrehabilitation.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Cardiomyopathy](https://medlineplus.gov/cardiomyopathy.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Chest Pain](https://medlineplus.gov/chestpain.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Congenital Heart Defects](https://medlineplus.gov/congenitalheartdefects.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | children, general | public_domain | acquired |
| [Coronary Artery Disease](https://medlineplus.gov/coronaryarterydisease.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Endocarditis](https://medlineplus.gov/endocarditis.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Heart Attack](https://medlineplus.gov/heartattack.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Heart Disease in Women](https://medlineplus.gov/heartdiseaseinwomen.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | women | public_domain | acquired |
| [Heart Diseases](https://medlineplus.gov/heartdiseases.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Heart Failure](https://medlineplus.gov/heartfailure.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Heart Health Tests](https://medlineplus.gov/hearthealthtests.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Heart Valve Diseases](https://medlineplus.gov/heartvalvediseases.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Pacemakers and Implantable Defibrillators](https://medlineplus.gov/pacemakersandimplantabledefibrillators.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Pericardial Disorders](https://medlineplus.gov/pericardialdisorders.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Peripheral Arterial Disease](https://medlineplus.gov/peripheralarterialdisease.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Pulmonary Hypertension](https://medlineplus.gov/pulmonaryhypertension.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [About Atrial Fibrillation](https://www.cdc.gov/heart-disease/about/atrial-fibrillation.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [About Cardiomyopathy](https://www.cdc.gov/heart-disease/about/cardiomyopathy.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [About Coronary Artery Disease (CAD)](https://www.cdc.gov/heart-disease/about/coronary-artery-disease.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [About Heart Attack Symptoms, Risk, and Recovery](https://www.cdc.gov/heart-disease/about/heart-attack.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [About Heart Failure](https://www.cdc.gov/heart-disease/about/heart-failure.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [About Peripheral Arterial Disease (PAD)](https://www.cdc.gov/heart-disease/about/peripheral-arterial-disease.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Heart Disease Risk Factors](https://www.cdc.gov/heart-disease/risk-factors/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Preventing Heart Disease](https://www.cdc.gov/heart-disease/prevention/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Cardiovascular diseases (CVDs) (summary of WHO fact sheet)](https://www.who.int/news-room/fact-sheets/detail/cardiovascular-diseases-(cvds)) | World Health Organization | — | fact_sheet_summary | global | general | summary_only | acquired |
| [High Blood Pressure](https://medlineplus.gov/highbloodpressure.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [High Blood Pressure in Pregnancy](https://medlineplus.gov/highbloodpressureinpregnancy.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | pregnancy | public_domain | acquired |
| [Low Blood Pressure](https://medlineplus.gov/lowbloodpressure.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [About High Blood Pressure](https://www.cdc.gov/high-blood-pressure/about/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [High Blood Pressure Risk Factors](https://www.cdc.gov/high-blood-pressure/risk-factors/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Preventing High Blood Pressure](https://www.cdc.gov/high-blood-pressure/prevention/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Hypertension (summary of WHO fact sheet)](https://www.who.int/news-room/fact-sheets/detail/hypertension) | World Health Organization | — | fact_sheet_summary | global | general | summary_only | acquired |
<!-- /sources -->

## Limitations (apply to the whole document)

- Written from the acquired PR 8 corpus only. Statements are quoted or closely paraphrased from a listed source; nothing here is new clinical guidance.
- [CLINICAL] Not reviewed by a clinician. Every corpus document is `pending_review`; production answers use none of it until a clinician approves an exact version.
- Most acquired text is US federal patient education (MedlinePlus, CDC, NCI). Screening ages, intervals, programmes and statistics in those pages are US-specific.
- Copyrighted guidelines (AHA, ESC, ACC, KDIGO, ADA, RSSDI, GOLD, GINA) are recorded as bibliographic metadata only; their recommendations are **not** in the corpus and are not summarised here.
- [SPEC] The VITA specification was never provided; nothing here is aligned to it.

## Dependencies

- `knowledge/manifests/*_sources.json` (evidence register input) and `knowledge/corpus/` (acquired text, checksummed in `knowledge/manifests/acquisition_log.json`).
- `docs/research/EVIDENCE_REGISTER.md` and `docs/knowledge/LICENSING_INVENTORY.md` (generated).
- Clinical approval of each document version through `POST /api/v1/admin/knowledge/documents/<key>/review` (clinician role).
