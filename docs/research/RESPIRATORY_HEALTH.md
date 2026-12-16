# Respiratory health — research summary (PR 8)

**Status:** corpus documentation. Not clinical guidance.

## Coverage

MedlinePlus and CDC pages on asthma (adult and children), COPD, chronic bronchitis, emphysema, interstitial lung diseases, pulmonary fibrosis, pulmonary rehabilitation, occupational health, air pollution and lung diseases in general; WHO asthma and COPD fact-sheet summaries (15 documents). No sleep apnoea page was acquired.

## Confusion handled

**Asthma vs COPD** — decomposed and both retrieved (tested). Asthma in children is a separate MedlinePlus topic with population = children, so child-specific questions can be answered from a child-specific source.

## Gaps

GOLD COPD strategy and GINA asthma strategy: copyrighted, not on the allowlist — blocked. [LEGAL] No Indian respiratory guideline acquired.

## Sources

<!-- sources: respiratory -->
| Source | Organisation | Date | Type | Geography | Population | Licence status | Acquisition |
|---|---|---|---|---|---|---|---|
| [GINA Global Strategy for Asthma Management and Prevention](https://ginasthma.org/) | Global Initiative for Asthma | — | not_acquired | global | general | blocked_licence | blocked |
| [GOLD Global Strategy for COPD](https://goldcopd.org/) | Global Initiative for Chronic Obstructive Lung Disease | — | not_acquired | global | general | blocked_licence | blocked |
| [Air Pollution](https://medlineplus.gov/airpollution.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Asthma](https://medlineplus.gov/asthma.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Asthma in Children](https://medlineplus.gov/asthmainchildren.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | children | public_domain | acquired |
| [COPD](https://medlineplus.gov/copd.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Chronic Bronchitis](https://medlineplus.gov/chronicbronchitis.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Emphysema](https://medlineplus.gov/emphysema.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Interstitial Lung Diseases](https://medlineplus.gov/interstitiallungdiseases.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Lung Diseases](https://medlineplus.gov/lungdiseases.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Occupational Health](https://medlineplus.gov/occupationalhealth.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | adults | public_domain | acquired |
| [Pulmonary Fibrosis](https://medlineplus.gov/pulmonaryfibrosis.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Pulmonary Rehabilitation](https://medlineplus.gov/pulmonaryrehabilitation.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [About Asthma](https://www.cdc.gov/asthma/about/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [About COPD](https://www.cdc.gov/copd/about/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Asthma (summary of WHO fact sheet)](https://www.who.int/news-room/fact-sheets/detail/asthma) | World Health Organization | — | fact_sheet_summary | global | general | summary_only | acquired |
| [Chronic obstructive pulmonary disease (COPD) (summary of WHO fact sheet)](https://www.who.int/news-room/fact-sheets/detail/chronic-obstructive-pulmonary-disease-(copd)) | World Health Organization | — | fact_sheet_summary | global | general | summary_only | acquired |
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
