# Cardiovascular risk models — documentation only (PR 8)

**Updated by Phase 23** (`CARDIOVASCULAR_MODEL_COMPARISON.md` is now the current record): calculators for Globorisk, PCE, Framingham BMI and LE8 are implemented and tested, but **none is approved or activated.** The table below is the Phase 8 record.

**Status:** documented. None of these models feeds the Vital Score (PR 5) or the Health Risk Engine (PR 6).

| Model | Record | What the record describes | Stored text | Applicability to India |
|---|---|---|---|---|
| WHO CVD risk charts (2019 revision, incl. South Asia) | `pubmed_31488387` | 10-year fatal and non-fatal CVD risk "adapted to the circumstances of 21 global regions"; models use age, smoking, systolic BP, diabetes history and total cholesterol (lab-based) | Full text, CC BY | Regionally recalibrated (South Asia); local validation in Indian cohorts is a separate question [CLINICAL] |
| WHO/ISH South-East Asia charts (PDF) | `who_south_asia_risk_charts_pdf` | Earlier chart set | Blocked (WHO copyright) | — |
| AHA PREVENT equations | `pubmed_37947085` | US-derived 10- and 30-year risk | Metadata only | Calibration in Indian populations not established in the record |
| SCORE2 / SCORE2-OP | `pubmed_34120177`, `pubmed_34120185` | European 10-year risk; OP for age ≥70 | Metadata only | Recalibrated for European risk regions only |
| Framingham general CVD profile | `pubmed_18212285` | US cohort | Metadata only | See recalibration study below |
| Framingham recalibrated for urban India | `pubmed_32518840` | "As there is no validated prognostic model for an Indian urban population, we have re-calibrated the original Framingham model" | Full text, CC BY | Urban Indian cohorts (CARRS, ICMR) only |
| ACC/AHA Pooled Cohort Equations (ASCVD) | `pubmed_24222018` | US 10-year ASCVD | Metadata only | Not established |
| Life's Essential 8 | `pubmed_35766027` | A cardiovascular **health** construct, not a risk prediction model | Metadata only | — |
| HCM Risk-SCD | `pubmed_24126876` | Sudden cardiac death risk in diagnosed hypertrophic cardiomyopathy; specialist use | Metadata only | Not for general populations |
| Lab vs non-lab tools in rural India | `pubmed_39660447` | Comparison study | Metadata only | Rural India |

## Rules

1. **Separate from the Vital Score.** The Vital Score is a wellness summary under clinician-approved configuration; it is not a risk model and is "never proof of safety".
2. **No calibration assumption.** No model's calibration is assumed to hold for India.
3. **No activation.** Implementing any model would need: the published coefficients under a licence that permits use, a clinician-approved configuration through the PR 6 governance flow, and validation evidence for the target population. None of these is in place. [CLINICAL] [LEGAL]
4. **SCD assessment is specialist.** Sudden cardiac death risk tools are disease-specific and are not offered to the public.

## Sources

<!-- sources: risk_models -->
| Source | Organisation | Date | Type | Geography | Population | Licence status | Acquisition |
|---|---|---|---|---|---|---|---|
| [Performance of the pooled cohort equation in South Asians: insights from a large integrated healthcare delivery system](https://pmc.ncbi.nlm.nih.gov/articles/PMC9789536/) | BMC cardiovascular disorders | 2022-12 | observational_study | south_asia, united_states | adults | cc_by | acquired |
| [2013 ACC/AHA guideline on the assessment of cardiovascular risk: a report of the American College of Cardiology/American Heart Association Task Force on Practice Guidelines](https://pubmed.ncbi.nlm.nih.gov/24222018/) | Circulation | 2014-06-24 | clinical_practice_guideline | united_states | adults | metadata_only | metadata_only |
| [Development and Validation of the American Heart Association's PREVENT Equations](https://pubmed.ncbi.nlm.nih.gov/37947085/) | Circulation | 2024-02-06 | risk_model_development_validation | united_states | adults | blocked_licence | metadata_only |
| [General cardiovascular risk profile for use in primary care: the Framingham Heart Study](https://pubmed.ncbi.nlm.nih.gov/18212285/) | Circulation | 2008-02-12 | risk_model_development_validation | united_states | adults | metadata_only | metadata_only |
| [Life's Essential 8: Updating and Enhancing the American Heart Association's Construct of Cardiovascular Health: A Presidential Advisory From the American Heart Association](https://pubmed.ncbi.nlm.nih.gov/35766027/) | Circulation | 2022-08-02 | scientific_statement | united_states | general | blocked_licence | metadata_only |
| [A novel clinical risk prediction model for sudden cardiac death in hypertrophic cardiomyopathy (HCM risk-SCD)](https://pubmed.ncbi.nlm.nih.gov/24126876/) | European heart journal | 2014-08-07 | risk_model_development_validation | europe | adults | metadata_only | metadata_only |
| [SCORE2 risk prediction algorithms: new models to estimate 10-year risk of cardiovascular disease in Europe](https://pubmed.ncbi.nlm.nih.gov/34120177/) | European heart journal | 2021-07-01 | risk_model_development_validation | europe | adults | metadata_only | metadata_only |
| [SCORE2-OP risk prediction algorithms: estimating incident cardiovascular event risk in older persons in four geographical risk regions](https://pubmed.ncbi.nlm.nih.gov/34120185/) | European heart journal | 2021-07-01 | risk_model_development_validation | europe | older_adults | metadata_only | metadata_only |
| [Cardiovascular risk assessment using non-laboratory based WHO CVD risk prediction chart with respect to hypertension status among older Indian adults: insights from nationally representative survey](https://pmc.ncbi.nlm.nih.gov/articles/PMC11410575/) | Frontiers in public health | 2024-09 | cross_sectional_survey | india | older_adults | cc_by | acquired |
| [Geographic and sociodemographic variation of cardiovascular disease risk in India: A cross-sectional study of 797,540 adults](https://pmc.ncbi.nlm.nih.gov/articles/PMC6007838/) | PLoS medicine | 2018-06 | cross_sectional_survey | india | adults | cc_by | acquired |
| [Cost-effectiveness of implementing risk-based cardiovascular disease (CVD) management using updated WHO CVD risk prediction charts in India](https://pmc.ncbi.nlm.nih.gov/articles/PMC10456130/) | PloS one | 2023-08 | cost_effectiveness_model | india | adults | cc_by | acquired |
| [Validation of the World Health Organization/ International Society of Hypertension (WHO/ISH) cardiovascular risk predictions in Sri Lankans based on findings from a prospective cohort study](https://pmc.ncbi.nlm.nih.gov/articles/PMC8183983/) | PloS one | 2021-06 | validation_study | sri_lanka | adults | cc_by | acquired |
| [World Health Organization cardiovascular disease risk charts: revised models to estimate risk in 21 global regions](https://pmc.ncbi.nlm.nih.gov/articles/PMC7025029/) | The Lancet. Global health | 2019-10 | risk_model_development_validation | global, south_asia, india | adults | cc_by | acquired |
| [Comparison of laboratory-based and non-laboratory-based cardiovascular risk prediction tools in rural India](https://pubmed.ncbi.nlm.nih.gov/39660447/) | Tropical medicine & international health : TM & IH | 2025-01 | observational_comparison | india | adults | metadata_only | metadata_only |
| [Cardiovascular risk prediction in India: Comparison of the original and recalibrated Framingham prognostic models in urban populations](https://pmc.ncbi.nlm.nih.gov/articles/PMC7255911/) | Wellcome Open Research | 2019-12-02 | risk_model_validation | india | adults | cc_by | acquired |
| [WHO/ISH risk prediction charts for South-East Asia (PDF)](https://www.who.int/docs/default-source/cardiovascular-diseases/south-asia.pdf) | World Health Organization | — | not_acquired | south_asia | general | blocked_licence | blocked |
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
