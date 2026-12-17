# Medical biomarker expansion (PR 8B)

Status: patient-education text about laboratory tests. **Pending clinical review.** This expansion adds **no**
reference ranges, thresholds, LOINC mappings or interpretation rules. The PR 4 laboratory interpretation engine
and its clinician-governed rules are unchanged. The assistant still refuses to say whether a personal result is
normal or abnormal (`personal_interpretation`), and now also refuses "my test was normal so I'm fine, right?"
(`reassurance`; fixed in PR 8B from safety item lab05).

## Acquired: 47 MedlinePlus lab-test pages (public domain)

| Source | Title | Licence |
|---|---|---|
| `medlineplus_test_anion_gap_blood_test` | Anion Gap Blood Test | public_domain |
| `medlineplus_test_basic_metabolic_panel_bmp` | Basic Metabolic Panel (BMP) | public_domain |
| `medlineplus_test_comprehensive_metabolic_panel_cmp` | Comprehensive Metabolic Panel (CMP) | public_domain |
| `medlineplus_test_diabetes_tests` | Diabetes Tests | public_domain |
| `medlineplus_test_ketones_in_blood` | Ketones in Blood | public_domain |
| `medlineplus_test_ketones_in_urine` | Ketones in Urine | public_domain |
| `medlineplus_test_homocysteine_test` | Homocysteine Test | public_domain |
| `medlineplus_test_mcv_mean_corpuscular_volume` | MCV (Mean Corpuscular Volume) | public_domain |
| `medlineplus_test_rdw_red_cell_distribution_width` | RDW (Red Cell Distribution Width) | public_domain |
| `medlineplus_test_blood_differential` | Blood Differential | public_domain |
| `medlineplus_test_methylmalonic_acid_mma_test` | Methylmalonic Acid (MMA) Test | public_domain |
| `medlineplus_test_kidney_stone_analysis` | Kidney Stone Analysis | public_domain |
| `medlineplus_test_sleep_study` | Sleep Study | public_domain |
| `medlineplus_test_bone_density_scan` | Bone Density Scan | public_domain |
| `medlineplus_test_celiac_disease_screening` | Celiac Disease Screening | public_domain |
| `medlineplus_test_ana_antinuclear_antibody_test` | ANA (Antinuclear Antibody) Test | public_domain |
| `medlineplus_test_rheumatoid_factor_rf_test` | Rheumatoid Factor (RF) Test | public_domain |
| `medlineplus_test_ccp_antibody_test` | CCP Antibody Test | public_domain |
| `medlineplus_test_hepatitis_testing` | Hepatitis Testing | public_domain |
| `medlineplus_test_tuberculosis_screening` | Tuberculosis Screening | public_domain |
| `medlineplus_test_depression_screening` | Depression Screening | public_domain |
| `medlineplus_test_obesity_screening` | Obesity Screening | public_domain |
| `medlineplus_test_lipase_tests` | Lipase Tests | public_domain |
| `medlineplus_test_amylase_test` | Amylase Test | public_domain |
| `medlineplus_test_fecal_occult_blood_test_fobt` | Fecal Occult Blood Test (FOBT) | public_domain |
| `medlineplus_test_cea_test` | CEA Test | public_domain |
| `medlineplus_test_tumor_marker_tests` | Tumor Marker Tests | public_domain |
| `medlineplus_test_ca_125_blood_test_ovarian_cancer` | CA-125 Blood Test (Ovarian Cancer) | public_domain |
| `medlineplus_test_brca_test` | BRCA Gene Test for Breast and Ovarian Cancer Risk | public_domain |
| `medlineplus_test_lactate_test` | Lactate Test | public_domain |
| `medlineplus_test_arterial_blood_gas_abg_test` | Arterial Blood Gas (ABG) Test | public_domain |
| `medlineplus_test_doppler_ultrasound` | Doppler Ultrasound | public_domain |
| `medlineplus_test_hemoglobin_electrophoresis` | Hemoglobin Electrophoresis | public_domain |
| `medlineplus_test_g6pd_test` | G6PD Test | public_domain |
| `medlineplus_test_diabetic_foot_exam` | Diabetic Foot Exam | public_domain |
| `medlineplus_test_how_to_understand_your_lab_results` | How to Understand Your Lab Results | public_domain |
| `medlineplus_test_renin_test` | Renin Test | public_domain |
| `medlineplus_test_catecholamine_tests` | Catecholamine Tests | public_domain |
| `medlineplus_test_lactate_dehydrogenase_ldh_test` | Lactate Dehydrogenase (LDH) Test | public_domain |
| `medlineplus_test_globulin_test` | Globulin Test | public_domain |
| `medlineplus_test_mpv_blood_test` | MPV Blood Test | public_domain |
| `medlineplus_test_blood_smear` | Blood Smear | public_domain |
| `medlineplus_test_alcohol_use_screening_tests` | Alcohol Use Screening Tests | public_domain |
| `medlineplus_test_cognitive_testing` | Cognitive Testing | public_domain |
| `medlineplus_test_fall_risk_assessment` | Fall Risk Assessment | public_domain |
| `medlineplus_test_vq_scan` | V/Q Scan | public_domain |
| `medlineplus_test_how_to_prepare_for_a_lab_test` | How to Prepare for a Lab Test | public_domain |

## Requested but not acquired

| Test | Why |
|---|---|
| Apolipoprotein B | No MedlinePlus or other public-domain test page exists. |
| Cystatin C | No MedlinePlus test page exists. |
| Lipoprotein(a) in South Asians | No CC BY population evidence was found, and no Lp(a) test page was acquired. |

## How the pages may be used

* They describe what a test measures, why it is ordered and how it is done. Ranges quoted on MedlinePlus pages are
  US laboratory practice and may differ from an Indian laboratory's report. Answers never compare a user's value
  with them.
* The LLM never classifies a result. Laboratory interpretation stays in the PR 4 rule engine, which uses only
  clinician-approved rule sets.
* Tests linked to sudden cardiac arrest: no page or answer claims that a laboratory value predicts cardiac arrest.

## Limitations [CLINICAL]

* US reference practice and units (mg/dL versus mmol/L) are as written by MedlinePlus. They are not converted.
* Point-of-care and Indian-specific test practices (e.g. HbA1c standardisation in India) are not covered.

## Phase 18A check against the Phase 18 §14 biomarker list (2026-12-17)

Every biomarker named in Phase 18 §14 was checked against the committed corpus by title. "Patient-level" counts
documents with a patient or public-health audience, or documents from before Phase 18 (which carry no audience
field and are MedlinePlus patient pages). No document was added for §14 in Phase 18A: the only gap found has
no permitted patient-level source.

| Biomarker (§14) | Patient-level sources | Research or clinician sources | Examples | Status |
|---|---|---|---|---|
| Complete blood count | 7 | 0 | Complete Blood Count (CBC); Hematocrit Test; Hemoglobin Test | covered |
| Lipid profile | 3 | 0 | Cholesterol Levels; Heart Disease Risk Assessment; Triglycerides Test | covered |
| Glucose | 2 | 0 | Blood Glucose Test; Glucose in Urine Test | covered |
| HbA1c | 2 | 0 | A1C Test for Diabetes and Prediabetes; Hemoglobin A1C (HbA1c) Test | covered |
| Kidney function | 3 | 0 | BUN (Blood Urea Nitrogen); Creatinine Test; Protein in Urine | covered |
| Liver function | 6 | 0 | ALT Blood Test; AST Test; Alkaline Phosphatase | covered |
| Thyroid function | 4 | 0 | TSH (Thyroid-stimulating hormone) Test; Thyroid Antibody Tests; Thyroxine (T4) Test | covered |
| Electrolytes | 5 | 0 | Carbon Dioxide (CO2) in Blood; Chloride Blood Test; Electrolyte Panel | covered |
| Iron studies | 1 | 0 | Iron Tests | covered |
| Ferritin | 1 | 0 | Ferritin Blood Test | covered |
| Vitamin D | 1 | 0 | Vitamin D Test | covered |
| Vitamin B12 | 1 | 0 | Vitamin B Test | covered |
| Folate | 1 | 0 | Vitamin B Test | covered |
| Urine albumin | 1 | 0 | Microalbumin Creatinine Ratio | covered |
| eGFR | 1 | 0 | Estimated Glomerular Filtration Rate (eGFR) and GFR Tests | covered |
| ApoB | 0 | 1 | A Comparison of Lipids and apoB in Asian Indians and Americans | research only — patient education gap |
| Lipoprotein(a) | 1 | 3 | Lipoprotein (a) Blood Test | covered |
| Cardiovascular biomarkers | 6 | 0 | C-Reactive Protein (CRP) Test; Creatine Kinase Test; D-Dimer Test | covered |

* **B12 and folate** are both covered by the MedlinePlus "Vitamin B Test" page (it explains B12 and folate tests).
* **ApoB** has no patient-education source. MedlinePlus has no ApoB test page (checked 2026-12-17: the candidate
  `lab-tests/apolipoprotein-b…` addresses return 404, and the MedlinePlus search returns only general cholesterol
  topics). The only ApoB source is a research comparison of lipids and apoB in Asian Indians and Americans. ApoB
  stays in the gap backlog; no explanation was written without a source.
* **Reference intervals versus decision limits.** Each MedlinePlus test record states that any ranges quoted are
  the page's general examples, that laboratories set their own reference ranges, and that they are not
  PreventVital thresholds (`clinical_applicability` and `limitations` in `knowledge/manifests/biomarker_sources.json`).
  Clinical decision limits (e.g. diagnostic HbA1c or LDL treatment targets) appear only inside guideline documents
  and are not extracted as thresholds. No threshold or interpretation was invented.
* **Operational catalogue.** The laboratory catalogue used for report parsing and interpretation was not changed.
