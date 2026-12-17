# Cardiac biomarkers — research summary (PR 8)

**Status:** profile documentation. No thresholds, LOINC codes or unit conversions are added by PR 8.

## Biomarker profiles

`preventvital/knowledge/profiles.biomarker_profiles()` builds one profile per laboratory or measurement page in the biomarkers category (71 profiles measured). Each has the 12 PR 8 fields (`BIOMARKER_FIELDS`): definition, what it measures, specimen collection, analytic method, units, biological variability, preparation and confounders, why it is ordered, associated conditions, limitations, interpretation dependencies and test risks. Each field is filled only by a matching section of the source page.

- **Analytic method, units and biological variability are always "missing"** with reason `laboratory_specification_required`: they depend on the laboratory and are not in patient-education pages. They are not filled from general knowledge.
- **Acute-care markers** (troponin, BNP/NT-proBNP, CK, D-dimer) are marked `clinical_context_required` and `wellness_input = false`: they are interpreted by clinicians in an acute setting and are **never** used by the Vital Score or the risk engine.

## Relationship to PR 2 and PR 4

The laboratory catalogue (PR 2) and interpretation rules (PR 4) are unchanged. Reference ranges and LOINC mappings remain whatever clinicians approve in the PR 4 rule registry; PR 8 adds education text only. [CLINICAL]

## Gaps

- No high-sensitivity troponin assay-specific material (assay-dependent). Fourth Universal Definition of MI (`pubmed_30153967`) is metadata only. [LEGAL]
- A MedlinePlus lipoprotein(a) test page is present; no ApoB page was acquired.

## Sources

<!-- sources: biomarkers -->
| Source | Organisation | Date | Type | Geography | Population | Licence status | Acquisition |
|---|---|---|---|---|---|---|---|
| [ICMR Standard Treatment Workflow: Approach to hyponatraemia](https://www.icmr.gov.in/icmrobject/uploads/STWs/1726567243_approach_to_hyponatremia.pdf) | Indian Council of Medical Research (ICMR) | — | standard_treatment_workflow | india | adults | reuse_permitted | acquired |
| [Fourth Universal Definition of Myocardial Infarction (2018)](https://pubmed.ncbi.nlm.nih.gov/30153967/) | Journal of the American College of Cardiology | 2018-10-30 | consensus_statement | global | adults | metadata_only | metadata_only |
| [ALT Blood Test](https://medlineplus.gov/lab-tests/alt-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [ANA (Antinuclear Antibody) Test](https://medlineplus.gov/lab-tests/ana-antinuclear-antibody-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [AST Test](https://medlineplus.gov/lab-tests/ast-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Albumin Blood Test](https://medlineplus.gov/lab-tests/albumin-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Alcohol Use Screening Tests](https://medlineplus.gov/lab-tests/alcohol-use-screening-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Aldosterone Test](https://medlineplus.gov/lab-tests/aldosterone-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Alkaline Phosphatase](https://medlineplus.gov/lab-tests/alkaline-phosphatase/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Amylase Test](https://medlineplus.gov/lab-tests/amylase-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Anion Gap Blood Test](https://medlineplus.gov/lab-tests/anion-gap-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Arterial Blood Gas (ABG) Test](https://medlineplus.gov/lab-tests/arterial-blood-gas-abg-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [BRCA Gene Test for Breast and Ovarian Cancer Risk](https://medlineplus.gov/lab-tests/brca-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [BUN (Blood Urea Nitrogen)](https://medlineplus.gov/lab-tests/bun-blood-urea-nitrogen/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Basic Metabolic Panel (BMP)](https://medlineplus.gov/lab-tests/basic-metabolic-panel-bmp/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Bilirubin Blood Test](https://medlineplus.gov/lab-tests/bilirubin-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Blood Differential](https://medlineplus.gov/lab-tests/blood-differential/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Blood Glucose Test](https://medlineplus.gov/lab-tests/blood-glucose-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Blood Smear](https://medlineplus.gov/lab-tests/blood-smear/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Bone Density Scan](https://medlineplus.gov/lab-tests/bone-density-scan/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [C-Peptide Test](https://medlineplus.gov/lab-tests/c-peptide-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [C-Reactive Protein (CRP) Test](https://medlineplus.gov/lab-tests/c-reactive-protein-crp-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [CA-125 Blood Test (Ovarian Cancer)](https://medlineplus.gov/lab-tests/ca-125-blood-test-ovarian-cancer/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [CCP Antibody Test](https://medlineplus.gov/lab-tests/ccp-antibody-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [CEA Test](https://medlineplus.gov/lab-tests/cea-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Calcium Blood Test](https://medlineplus.gov/lab-tests/calcium-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Carbon Dioxide (CO2) in Blood](https://medlineplus.gov/lab-tests/carbon-dioxide-co2-in-blood/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Catecholamine Tests](https://medlineplus.gov/lab-tests/catecholamine-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Celiac Disease Screening](https://medlineplus.gov/lab-tests/celiac-disease-screening/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Chloride Blood Test](https://medlineplus.gov/lab-tests/chloride-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Cholesterol Levels](https://medlineplus.gov/lab-tests/cholesterol-levels/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Cognitive Testing](https://medlineplus.gov/lab-tests/cognitive-testing/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Colorectal Cancer Screening Tests](https://medlineplus.gov/lab-tests/colorectal-cancer-screening-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Complete Blood Count (CBC)](https://medlineplus.gov/lab-tests/complete-blood-count-cbc/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Comprehensive Metabolic Panel (CMP)](https://medlineplus.gov/lab-tests/comprehensive-metabolic-panel-cmp/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Cortisol Test](https://medlineplus.gov/lab-tests/cortisol-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Creatine Kinase Test](https://medlineplus.gov/lab-tests/creatine-kinase-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Creatinine Test](https://medlineplus.gov/lab-tests/creatinine-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [D-Dimer Test](https://medlineplus.gov/lab-tests/d-dimer-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Depression Screening](https://medlineplus.gov/lab-tests/depression-screening/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Diabetes Tests](https://medlineplus.gov/lab-tests/diabetes-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Diabetic Foot Exam](https://medlineplus.gov/lab-tests/diabetic-foot-exam/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Doppler Ultrasound](https://medlineplus.gov/lab-tests/doppler-ultrasound/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Echocardiography](https://medlineplus.gov/lab-tests/echocardiography/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Electrocardiogram](https://medlineplus.gov/lab-tests/electrocardiogram/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Electrolyte Panel](https://medlineplus.gov/lab-tests/electrolyte-panel/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Erythrocyte Sedimentation Rate (ESR)](https://medlineplus.gov/lab-tests/erythrocyte-sedimentation-rate-esr/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Estimated Glomerular Filtration Rate (eGFR) and GFR Tests](https://medlineplus.gov/lab-tests/estimated-glomerular-filtration-rate-egfr-and-gfr-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Fall Risk Assessment](https://medlineplus.gov/lab-tests/fall-risk-assessment/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Fasting for a Blood Test](https://medlineplus.gov/lab-tests/fasting-for-a-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Fecal Occult Blood Test (FOBT)](https://medlineplus.gov/lab-tests/fecal-occult-blood-test-fobt/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Ferritin Blood Test](https://medlineplus.gov/lab-tests/ferritin-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [G6PD Test](https://medlineplus.gov/lab-tests/g6pd-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Gamma-glutamyl Transferase (GGT) Test](https://medlineplus.gov/lab-tests/gamma-glutamyl-transferase-ggt-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Globulin Test](https://medlineplus.gov/lab-tests/globulin-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Glucose in Urine Test](https://medlineplus.gov/lab-tests/glucose-in-urine-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Heart Disease Risk Assessment](https://medlineplus.gov/lab-tests/heart-disease-risk-assessment/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Hematocrit Test](https://medlineplus.gov/lab-tests/hematocrit-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Hemoglobin A1C (HbA1c) Test](https://medlineplus.gov/lab-tests/hemoglobin-a1c-hba1c-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Hemoglobin Electrophoresis](https://medlineplus.gov/lab-tests/hemoglobin-electrophoresis/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Hemoglobin Test](https://medlineplus.gov/lab-tests/hemoglobin-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Hepatitis Testing](https://medlineplus.gov/lab-tests/hepatitis-testing/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Homocysteine Test](https://medlineplus.gov/lab-tests/homocysteine-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [How to Prepare for a Lab Test](https://medlineplus.gov/lab-tests/how-to-prepare-for-a-lab-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [How to Understand Your Lab Results](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Human Papillomavirus (HPV) Test](https://medlineplus.gov/lab-tests/human-papillomavirus-hpv-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | women | public_domain | acquired |
| [Insulin in Blood Test](https://medlineplus.gov/lab-tests/insulin-in-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Iron Tests](https://medlineplus.gov/lab-tests/iron-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Ketones in Blood](https://medlineplus.gov/lab-tests/ketones-in-blood/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Ketones in Urine](https://medlineplus.gov/lab-tests/ketones-in-urine/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Kidney Stone Analysis](https://medlineplus.gov/lab-tests/kidney-stone-analysis/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Lactate Dehydrogenase (LDH) Test](https://medlineplus.gov/lab-tests/lactate-dehydrogenase-ldh-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Lactate Test](https://medlineplus.gov/lab-tests/lactate-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Lipase Tests](https://medlineplus.gov/lab-tests/lipase-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Lipoprotein (a) Blood Test](https://medlineplus.gov/lab-tests/lipoprotein-a-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Liver Function Tests](https://medlineplus.gov/lab-tests/liver-function-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Lung Function Tests](https://medlineplus.gov/lab-tests/lung-function-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [MCV (Mean Corpuscular Volume)](https://medlineplus.gov/lab-tests/mcv-mean-corpuscular-volume/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [MPV Blood Test](https://medlineplus.gov/lab-tests/mpv-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Magnesium Blood Test](https://medlineplus.gov/lab-tests/magnesium-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Measuring Blood Pressure](https://medlineplus.gov/lab-tests/measuring-blood-pressure/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Mental Health Screening](https://medlineplus.gov/lab-tests/mental-health-screening/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Methylmalonic Acid (MMA) Test](https://medlineplus.gov/lab-tests/methylmalonic-acid-mma-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Microalbumin Creatinine Ratio](https://medlineplus.gov/lab-tests/microalbumin-creatinine-ratio/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Natriuretic Peptide Tests (BNP, NT-proBNP)](https://medlineplus.gov/lab-tests/natriuretic-peptide-tests-bnp-nt-probnp/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Obesity Screening](https://medlineplus.gov/lab-tests/obesity-screening/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Pap Smear](https://medlineplus.gov/lab-tests/pap-smear/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | women | public_domain | acquired |
| [Parathyroid Hormone (PTH) Test](https://medlineplus.gov/lab-tests/parathyroid-hormone-pth-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Partial Thromboplastin Time (PTT) Test](https://medlineplus.gov/lab-tests/partial-thromboplastin-time-ptt-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Phosphate in Blood Test](https://medlineplus.gov/lab-tests/phosphate-in-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Platelet Tests](https://medlineplus.gov/lab-tests/platelet-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Potassium Blood Test](https://medlineplus.gov/lab-tests/potassium-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Prostate-Specific Antigen (PSA) Test](https://medlineplus.gov/lab-tests/prostate-specific-antigen-psa-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | men | public_domain | acquired |
| [Protein in Urine](https://medlineplus.gov/lab-tests/protein-in-urine/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Prothrombin Time Test and INR (PT/INR)](https://medlineplus.gov/lab-tests/prothrombin-time-test-and-inr-ptinr/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Pulse Oximetry](https://medlineplus.gov/lab-tests/pulse-oximetry/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [RDW (Red Cell Distribution Width)](https://medlineplus.gov/lab-tests/rdw-red-cell-distribution-width/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Red Blood Cell (RBC) Count](https://medlineplus.gov/lab-tests/red-blood-cell-rbc-count/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Red Blood Cell (RBC) Indices](https://medlineplus.gov/lab-tests/red-blood-cell-rbc-indices/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Renin Test](https://medlineplus.gov/lab-tests/renin-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Reticulocyte Count](https://medlineplus.gov/lab-tests/reticulocyte-count/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Rheumatoid Factor (RF) Test](https://medlineplus.gov/lab-tests/rheumatoid-factor-rf-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Skin Cancer Screening](https://medlineplus.gov/lab-tests/skin-cancer-screening/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Sleep Study](https://medlineplus.gov/lab-tests/sleep-study/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Sodium Blood Test](https://medlineplus.gov/lab-tests/sodium-blood-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Stress Tests](https://medlineplus.gov/lab-tests/stress-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [TSH (Thyroid-stimulating hormone) Test](https://medlineplus.gov/lab-tests/tsh-thyroid-stimulating-hormone-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Thyroid Antibody Tests](https://medlineplus.gov/lab-tests/thyroid-antibody-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Thyroxine (T4) Test](https://medlineplus.gov/lab-tests/thyroxine-t4-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Total Protein and Albumin/Globulin (A/G) Ratio](https://medlineplus.gov/lab-tests/total-protein-and-albumin-globulin-a-g-ratio/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Triglycerides Test](https://medlineplus.gov/lab-tests/triglycerides-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Triiodothyronine (T3) Tests](https://medlineplus.gov/lab-tests/triiodothyronine-t3-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Troponin Test](https://medlineplus.gov/lab-tests/troponin-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Tuberculosis Screening](https://medlineplus.gov/lab-tests/tuberculosis-screening/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Tumor Marker Tests](https://medlineplus.gov/lab-tests/tumor-marker-tests/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Uric Acid Test](https://medlineplus.gov/lab-tests/uric-acid-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [V/Q Scan](https://medlineplus.gov/lab-tests/vq-scan/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Vitamin B Test](https://medlineplus.gov/lab-tests/vitamin-b-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Vitamin D Test](https://medlineplus.gov/lab-tests/vitamin-d-test/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [White Blood Count (WBC)](https://medlineplus.gov/lab-tests/white-blood-count-wbc/) | MedlinePlus (US National Library of Medicine) | — | patient_education_test_information | united_states | general | public_domain | acquired |
| [Blood Tests: Blood Tests](https://www.nhlbi.nih.gov/health/blood-tests) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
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
