# Chronic kidney disease — research summary (PR 8)

**Status:** corpus documentation. Not clinical guidance.

## Coverage

MedlinePlus pages on kidney diseases, chronic kidney disease, kidney failure, kidney stones, dialysis and kidney transplantation; CDC pages on CKD, its risk factors and testing (9 documents). Kidney test pages (e.g. creatinine, urine tests), where acquired, are in the biomarkers category; diabetes and kidney disease is in the diabetes category.

## Confusion handled

**Kidney stones vs CKD** — different conditions with different pages; decomposition retrieves both (tested).

## Gaps

KDIGO 2024 CKD guideline (`pubmed_38490803`): copyrighted, metadata only. [LEGAL] No staging thresholds are stated by PreventVital; eGFR and albuminuria interpretation remain in clinician-approved PR 4 rules. [CLINICAL]

## Sources

<!-- sources: kidney_health -->
| Source | Organisation | Date | Type | Geography | Population | Licence status | Acquisition |
|---|---|---|---|---|---|---|---|
| [KDIGO guideline documents](https://kdigo.org/) | KDIGO | — | not_acquired | global | general | blocked_licence | blocked |
| [KDIGO 2024 Clinical Practice Guideline for the Evaluation and Management of Chronic Kidney Disease](https://pubmed.ncbi.nlm.nih.gov/38490803/) | Kidney international | 2024-04 | clinical_practice_guideline | global | adults, children | metadata_only | metadata_only |
| [Chronic Kidney Disease](https://medlineplus.gov/chronickidneydisease.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Dialysis](https://medlineplus.gov/dialysis.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Kidney Diseases](https://medlineplus.gov/kidneydiseases.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Kidney Failure](https://medlineplus.gov/kidneyfailure.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Kidney Stones](https://medlineplus.gov/kidneystones.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Kidney Transplantation](https://medlineplus.gov/kidneytransplantation.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Chronic Kidney Disease Basics](https://www.cdc.gov/kidney-disease/about/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Risk Factors for Chronic Kidney Disease](https://www.cdc.gov/kidney-disease/risk-factors/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Testing for Chronic Kidney Disease](https://www.cdc.gov/kidney-disease/testing/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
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
