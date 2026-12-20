# Non-communicable disease (NCD) knowledge base — research summary (PR 8)

**Status:** research and corpus documentation. Not clinical guidance. Last updated 2026-12-16.

## Purpose

Describe what the PR 8 corpus holds about NCDs as a group, how it is organised, and where the gaps are. Condition-level detail is in the topic documents listed below and in `DISEASE_COVERAGE_MATRIX.md`.

## Scope and organisation

- 356 sources were investigated (see `EVIDENCE_REGISTER.md`): 316 acquired, 22 metadata-only, 18 blocked.
- Acquired documents are grouped into 21 categories under `knowledge/corpus/<category>/`; 71 condition profiles map conditions to topics (`preventvital/knowledge/profiles.py`).
- Topic documents: `CARDIOVASCULAR_HEALTH.md`, `PREVENTIVE_CARDIOLOGY.md`, `CARDIAC_BIOMARKERS.md`, `CARDIAC_ARREST_SAFETY.md`, `CVD_RISK_MODELS.md`, `DIABETES_RESEARCH.md`, `CANCER_PREVENTION.md`, `RESPIRATORY_HEALTH.md`, `CHRONIC_KIDNEY_DISEASE.md`, `INDIAN_NCD_EPIDEMIOLOGY.md`.

## What the sources say about NCDs as a group

- The National NCD Monitoring Survey paper reports that "In India, mortality from noncommunicable diseases (NCDs) accounted to 65% of total deaths in 2019" and that NCD DALYs rose from 30.5% (1990) to 55.4% (2016) (`pubmed_33651825`, CC BY, quoting GBD estimates).
- The WHO NCD fact-sheet entry is an original PreventVital summary (WHO text is not stored); see `who_factsheet_noncommunicable_diseases`.
- These are **population** statistics. They do not estimate any individual's risk, and PreventVital never presents them as one (answer-layer confusion rule *prevalence vs individual probability*).

## Gaps

- Indian national programme documents (NP-NCD operational guidelines, ICMR-NIN dietary guidelines) are **blocked**: hosts not on the allowlist and reuse terms not verified. [LEGAL]
- No Indian screening schedule is in the corpus; none is stated by PreventVital. [CLINICAL]
- Musculoskeletal, autoimmune, endocrine, liver and neurological topics have 1–4 sources each; see the coverage matrix.

## Population-level sources in the corpus

<!-- sources: ncd,population_health -->
| Source | Organisation | Date | Type | Geography | Population | Licence status | Acquisition |
|---|---|---|---|---|---|---|---|
| [Cochrane systematic reviews](https://www.cochrane.org/) | Cochrane | — | not_acquired | global | general | blocked_licence | blocked |
| [NCD Countdown 2030: worldwide trends in non-communicable disease mortality and progress towards Sustainable Development Goal target 3.4](https://pubmed.ncbi.nlm.nih.gov/30264707/) | Lancet (London, England) | 2018-09-22 | global_analysis | global | general | metadata_only | metadata_only |
| [NHS health A to Z](https://www.nhs.uk/) | NHS (England) | — | not_acquired | united_kingdom | general | blocked_licence | blocked |
| [National Programme for Prevention and Control of Non-Communicable Diseases (NP-NCD): Training Module for Medical Officers](https://nhm.gov.in/New-Update-2025-26/Whats-new/NCD-Medical-Officers.pdf) | National Health Mission (NHM), Ministry of Health and Family Welfare | 2025-11 | national_programme_training_manual | india | adults | reuse_permitted | acquired |
| [National Programme for Prevention and Control of Non-Communicable Diseases (NP-NCD): Training Module for Programme Managers](https://nhm.gov.in/New-Update-2025-26/Whats-new/Training-Modules-NCDs.pdf) | National Health Mission (NHM), Ministry of Health and Family Welfare | 2025-11 | national_programme_training_manual | india | adults | reuse_permitted | acquired |
| [NICE guidelines](https://www.nice.org.uk/) | National Institute for Health and Care Excellence | — | not_acquired | united_kingdom | general | blocked_access | blocked |
| [About Chronic Diseases](https://www.cdc.gov/chronic-disease/about/index.html) | US Centers for Disease Control and Prevention | — | patient_education_page | united_states | general | public_domain | acquired |
| [Noncommunicable diseases (summary of WHO fact sheet)](https://www.who.int/news-room/fact-sheets/detail/noncommunicable-diseases) | World Health Organization | — | fact_sheet_summary | global | general | summary_only | acquired |
| [Children's Health](https://medlineplus.gov/childrenshealth.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | children | public_domain | acquired |
| [Disabilities](https://medlineplus.gov/disabilities.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Environmental Health](https://medlineplus.gov/environmentalhealth.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Genetic Testing](https://medlineplus.gov/genetictesting.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Health Disparities](https://medlineplus.gov/healthdisparities.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Men's Health](https://medlineplus.gov/menshealth.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | men | public_domain | acquired |
| [Menopause](https://medlineplus.gov/menopause.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | women | public_domain | acquired |
| [Older Adult Health](https://medlineplus.gov/olderadulthealth.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | older_adults | public_domain | acquired |
| [Tuberculosis](https://medlineplus.gov/tuberculosis.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Women's Health](https://medlineplus.gov/womenshealth.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | women | public_domain | acquired |
| [Prevalence of diabetes and pre-diabetes and associated risk factors among tuberculosis patients in India](https://pmc.ncbi.nlm.nih.gov/articles/PMC3406054/) | PloS one | 2012 | cross_sectional_study | india | adults | cc_by | acquired |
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
