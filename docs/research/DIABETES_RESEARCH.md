# Diabetes — research summary (PR 8)

**Status:** corpus documentation. Not clinical guidance.

## Coverage

MedlinePlus topics (diabetes, type 1, type 2, prediabetes, diabetes and pregnancy, diabetes in children and teens, complications, diabetic eye, heart, kidney and nerve problems, hyper- and hypoglycaemia, metabolic syndrome), CDC diabetes pages (types, gestational diabetes, low blood sugar, A1C testing, prevention) and a WHO diabetes fact-sheet summary (23 documents). Glucose and HbA1c test pages are in the biomarkers category.

## Confusions handled

- **Type 1 vs type 2** — comparison questions are decomposed and both topic pages are retrieved (tested).
- **Fasting vs unspecified glucose** — the answer verifier refuses a number whose unit or context is not in the cited sentence; PR 4 interpretation rules remain the only place a glucose value is classified, and only under clinician-approved rules.

## Indian guidance

- RSSDI-ESI 2020 recommendations (`pubmed_32699774`): CC BY-NC-SA — metadata only. ADA Standards of Care 2025 (`pubmed_39651986`): metadata only. [LEGAL]
- ICMR-INDIAB national prevalence report (`pubmed_37301218`): metadata only.

## Population applicability

Gestational diabetes and pregnancy-related text is labelled with population = pregnancy only where the source says so. Adult guidance is never presented as applying to children or pregnancy: the retriever flags "population not specific" and the verifier rejects population claims the source does not make.

## Sources

<!-- sources: diabetes -->
| Source | Organisation | Date | Type | Geography | Population | Licence status | Acquisition |
|---|---|---|---|---|---|---|---|
| [American Diabetes Association patient information](https://diabetes.org/) | American Diabetes Association | — | not_acquired | united_states | general | blocked_access | blocked |
| [Prevalence of gestational diabetes using IADPSG criteria in North India: A cross-sectional study](https://pmc.ncbi.nlm.nih.gov/articles/PMC13018444/) | Bioinformation | 2025 | observational_study | india | pregnancy | cc_by | acquired |
| [Screening for gestational diabetes, Ahmedabad, India](https://pmc.ncbi.nlm.nih.gov/articles/PMC9306388/) | Bulletin of the World Health Organization | 2022 | observational_study | india | pregnancy | cc_by | acquired |
| [A Six-Month Prospective Audit of Hypoglycemia in Non-Critically Ill Inpatients at a Tertiary Care Hospital in North India: Prevalence, Presentation, and Prevention](https://pmc.ncbi.nlm.nih.gov/articles/PMC11680953/) | Cureus | 2024-11 | prospective_audit | india | adults | cc_by | acquired |
| [2. Diagnosis and Classification of Diabetes: Standards of Care in Diabetes-2025](https://pubmed.ncbi.nlm.nih.gov/39651986/) | Diabetes care | 2025-01-01 | clinical_practice_guideline | united_states | general | metadata_only | metadata_only |
| [ICMR Guidelines for Management of Type 1 Diabetes](https://www.icmr.gov.in/icmrobject/custom_data/pdf/resource-guidelines/ICMR_Guidelines_for_Management_of_Type_1_Diabetes.pdf) | Indian Council of Medical Research (ICMR) | — | national_guideline | india | children, adults | reuse_permitted | acquired |
| [ICMR Guidelines for Management of Type 2 Diabetes (2018)](https://www.icmr.gov.in/icmrobject/custom_data/pdf/resource-guidelines/ICMR_GuidelinesType2diabetes2018_0.pdf) | Indian Council of Medical Research (ICMR) | 2018 | national_guideline | india | adults | reuse_permitted | acquired |
| [ICMR Standard Treatment Workflow: Diabetes mellitus type 1](https://www.icmr.gov.in/icmrobject/uploads/STWs/1726567249_diabetes_mellitus_type_1.pdf) | Indian Council of Medical Research (ICMR) | — | standard_treatment_workflow | india | general | reuse_permitted | acquired |
| [ICMR Standard Treatment Workflow: Diabetes mellitus type 2](https://www.icmr.gov.in/icmrobject/uploads/STWs/1726567245_diabetes_mellitus_type_2.pdf) | Indian Council of Medical Research (ICMR) | — | standard_treatment_workflow | india | adults | reuse_permitted | acquired |
| [ICMR Standard Treatment Workflow: Diabetic foot](https://www.icmr.gov.in/icmrobject/uploads/STWs/1726567742_diabetic_foot.pdf) | Indian Council of Medical Research (ICMR) | — | standard_treatment_workflow | india | adults | reuse_permitted | acquired |
| [ICMR Standard Treatment Workflow: Diabetic ketoacidosis](https://www.icmr.gov.in/icmrobject/uploads/STWs/1726567244_diabetic_ketoacidosis.pdf) | Indian Council of Medical Research (ICMR) | — | standard_treatment_workflow | india | general | reuse_permitted | acquired |
| [ICMR Standard Treatment Workflow: Diabetic retinopathy](https://www.icmr.gov.in/icmrobject/uploads/STWs/1726569102_diabetic_retinopathy.pdf) | Indian Council of Medical Research (ICMR) | — | standard_treatment_workflow | india | adults | reuse_permitted | acquired |
| [RSSDI-ESI Clinical Practice Recommendations for the Management of Type 2 Diabetes Mellitus 2020](https://pubmed.ncbi.nlm.nih.gov/32699774/) | Indian journal of endocrinology and metabolism | 2020-01 | clinical_practice_guideline | india | adults | blocked_licence | metadata_only |
| [Negotiating Gestational Diabetes Mellitus in India: A National Approach](https://pmc.ncbi.nlm.nih.gov/articles/PMC8467131/) | Medicina (Kaunas, Lithuania) | 2021 | narrative_review | india | pregnancy | cc_by | acquired |
| [Diabetes](https://medlineplus.gov/diabetes.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetes Complications](https://medlineplus.gov/diabetescomplications.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetes Type 1](https://medlineplus.gov/diabetestype1.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetes Type 2](https://medlineplus.gov/diabetestype2.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetes and Kidney Disease](https://medlineplus.gov/diabetesandkidneydisease.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetes and Pregnancy](https://medlineplus.gov/diabetesandpregnancy.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | pregnancy | public_domain | acquired |
| [Diabetes in Children and Teens](https://medlineplus.gov/diabetesinchildrenandteens.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | children | public_domain | acquired |
| [Diabetic Eye Problems](https://medlineplus.gov/diabeticeyeproblems.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetic Heart Disease](https://medlineplus.gov/diabeticheartdisease.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetic Nerve Problems](https://medlineplus.gov/diabeticnerveproblems.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Hyperglycemia](https://medlineplus.gov/hyperglycemia.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Hypoglycemia](https://medlineplus.gov/hypoglycemia.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Metabolic Syndrome](https://medlineplus.gov/metabolicsyndrome.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Prediabetes](https://medlineplus.gov/prediabetes.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [RBSK Guidance Document on Diabetes Mellitus in Children (2026)](https://nhm.gov.in/images/pdf/programmes/RBSK/Guidance-Document-on-Diabetes-Mellitus-in-Children-2026_English.pdf) | National Health Mission (NHM), Ministry of Health and Family Welfare | 2026 | national_programme_guidance | india | children | reuse_permitted | acquired |
| [After Your Baby is Born](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/gestational/after-your-baby-is-born) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Definition & Facts of Gestational Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/gestational/definition-facts) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetes & Foot Problems](https://www.niddk.nih.gov/health-information/diabetes/overview/preventing-problems/foot-problems) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetes Tests & Diagnosis](https://www.niddk.nih.gov/health-information/diabetes/overview/tests-diagnosis) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetes, Gum Disease, & Other Dental Problems](https://www.niddk.nih.gov/health-information/diabetes/overview/preventing-problems/gum-disease-dental-problems) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetes, Heart Disease, & Stroke](https://www.niddk.nih.gov/health-information/diabetes/overview/preventing-problems/heart-disease-stroke) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetes, Sexual, & Bladder Problems](https://www.niddk.nih.gov/health-information/diabetes/overview/preventing-problems/sexual-bladder-problems) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetic Eye Disease](https://www.niddk.nih.gov/health-information/diabetes/overview/preventing-problems/diabetic-eye-disease) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Diabetic Kidney Disease](https://www.niddk.nih.gov/health-information/diabetes/overview/preventing-problems/diabetic-kidney-disease) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Healthy Living with Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/healthy-living-with-diabetes) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Insulin Resistance & Prediabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/prediabetes-insulin-resistance) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Insulin, Medicines, & Other Diabetes Treatments](https://www.niddk.nih.gov/health-information/diabetes/overview/insulin-medicines-treatments) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Low Blood Glucose (Hypoglycemia)](https://www.niddk.nih.gov/health-information/diabetes/overview/preventing-problems/low-blood-glucose-hypoglycemia) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Managing & Treating Gestational Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/gestational/management-treatment) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Managing Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/managing-diabetes) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Preventing Gestational Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/gestational/prevention) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Preventing Type 2 Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/preventing-type-2-diabetes) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Risk Factors for Type 2 Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/risk-factors-type-2-diabetes) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Symptoms & Causes of Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/symptoms-causes) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Symptoms & Causes of Gestational Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/gestational/symptoms-causes) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Tests & Diagnosis for Gestational Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/gestational/tests-diagnosis) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Type 1 Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/type-1-diabetes) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Type 2 Diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/type-2-diabetes) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [What Is Diabetes?](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes) | National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Prevalence and predictors of hypoglycemia in older outpatients with type 2 diabetes mellitus](https://pmc.ncbi.nlm.nih.gov/articles/PMC11361436/) | PloS one | 2024 | observational_study | global | older_adults | cc_by | acquired |
| [RSSDI guidance](https://rssdi.in/) | Research Society for the Study of Diabetes in India | — | not_acquired | india | general | blocked_access | blocked |
| [A1C Test for Diabetes and Prediabetes](https://www.cdc.gov/diabetes/diabetes-testing/prediabetes-a1c-test.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Diabetes Basics](https://www.cdc.gov/diabetes/about/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Diabetes and Your Heart](https://www.cdc.gov/diabetes/diabetes-complications/diabetes-and-your-heart.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Gestational Diabetes](https://www.cdc.gov/diabetes/about/gestational-diabetes.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | pregnancy | public_domain | acquired |
| [Healthy Weight](https://www.cdc.gov/diabetes/living-with/healthy-weight.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Helping Friends and Family With Diabetes](https://www.cdc.gov/diabetes/caring/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Low Blood Sugar (Hypoglycemia)](https://www.cdc.gov/diabetes/about/low-blood-sugar-hypoglycemia.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Prediabetes – Your Chance to Prevent Type 2 Diabetes](https://www.cdc.gov/diabetes/prevention-type-2/prediabetes-prevent-type-2.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Type 1 Diabetes](https://www.cdc.gov/diabetes/about/about-type-1-diabetes.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Type 2 Diabetes](https://www.cdc.gov/diabetes/about/about-type-2-diabetes.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Diabetes (summary of WHO fact sheet)](https://www.who.int/news-room/fact-sheets/detail/diabetes) | World Health Organization | — | fact_sheet_summary | global | general | summary_only | acquired |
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
