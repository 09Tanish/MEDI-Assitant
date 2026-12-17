# Cardiac arrest safety — research and design record (PR 8)

**Status:** implemented pathway, **pending clinical review** (version `adult-arrest-2026-12-16`). Not a substitute for CPR training.

## Principles implemented

1. **Emergency first, never through RAG.** `preventvital/knowledge/safety.precheck` runs MediBot's emergency detector and `emergency.assess` before any retrieval. An active or preparedness cardiac-arrest question returns the fixed pathway from `cardiac_arrest.py`; the retriever and any LLM are never called (tested: `test_api_arrest_question_never_reaches_retrieval`).
2. **Active emergency vs education.** `emergency.assess` returns `active`, `preparedness`, `educational` or `none`:
   - *active* — signs or actions (collapsed, not breathing, no pulse, gasping, unresponsive, heart stopped), first-person or bystander cues, or any MediBot symptom match.
   - *preparedness* — "what should I do if…", how to do CPR, how to use an AED, "What is CPR?": action steps are shown.
   - *educational* — only condition **names** (heart attack, stroke, cardiac arrest, SCA) inside an educational frame (what is, difference between, X vs Y) with no active cue. The answer is retrieved and cited, and carries a fixed banner: call 112 if it is happening now.
   - Self-harm crisis is never downgraded, whatever else the message says.
3. **Separation of concepts.** Long-term risk (risk engine, PR 6), wellness scores (Vital Score, PR 5), sudden cardiac death assessment (specialist, not implemented) and emergency recognition (this pathway) are separate. Fixed notices state: "PreventVital cannot detect or rule out cardiac arrest. Its scores, risk results and routine blood tests do not predict sudden cardiac arrest." No arrest probability is ever produced.

## The adult pathway and its traceability

Each step carries an exact support sentence that `verify_pathway()` checks against the acquired source it cites. PR 8: 7 of 8 steps verified verbatim. **PR 8B: 8 of 8**: `follow_dispatcher` is now traced to a CC BY systematic review (research evidence, not a guideline; its practical wording is still not in any source). See `ADVANCED_CARDIAC_ARREST_RESEARCH.md`.

| Step | Source | Verified | Note |
|---|---|---|---|
| check_response | MedlinePlus CPR, "How is CPR done?" | yes | |
| call_112 | MedlinePlus CPR | yes | Source says 911 (US); localised to 112 |
| follow_dispatcher | `pubmed_34030706` (PMC CC BY systematic review), Abstract | yes (PR 8B) | Research evidence that dispatcher-assisted CPR improves neurologically intact survival; "put the phone on speaker, stay on the line" is not in the source. Pending clinical review. [CLINICAL] |
| get_aed | MedlinePlus CPR | yes | |
| compressions | MedlinePlus CPR | yes | "about 100 to 120 pushes per minute" |
| hands_only | MedlinePlus CPR | yes | Teen/adult |
| use_aed | MedlinePlus CPR | yes | |
| children | MedlinePlus CPR | yes | Children need breaths; operator instructions |

Each step is also stored as a `knowledge_claims` row (`claim_type = emergency_action`) that a clinician approves or rejects against its exact text hash; editing the text returns it to `pending_review`.

## Verification against AHA, ILCOR and Indian guidance — what was and was not possible

- **AHA 2025 Adult BLS** (`pubmed_41122888`) and **AHA 2020** (`pubmed_33081529`): recorded as metadata. The AHA web guideline (cpr.heart.org) returned HTTP 403 to the fetcher. The 2025 abstract was read; it does not state dispatcher instructions. AHA 2020 has no abstract in PubMed.
- **ILCOR 2020 adult BLS CoSTR** (`pubmed_33084391`): metadata; the abstract does not state dispatcher instructions.
- **Indian Resuscitation Council**: no BLS guideline was found in PubMed and the council's website is not on the allowlist — **blocked**.
- Therefore the pathway is verified against **MedlinePlus only**. [CLINICAL] A clinician must compare it with the current AHA/ILCOR and Indian Resuscitation Council guidance before approval. [LEGAL] Use of AHA/ILCOR text would need permission.

## Cardiac arrest sources

<!-- sources: cardiac_arrest -->
| Source | Organisation | Date | Type | Geography | Population | Licence status | Acquisition |
|---|---|---|---|---|---|---|---|
| [AHA Adult Basic Life Support (CPR & ECC guidelines web page)](https://cpr.heart.org/en/resuscitation-science/cpr-and-ecc-guidelines/adult-basic-life-support) | American Heart Association | — | not_acquired | united_states | general | blocked_access | blocked |
| [Outcomes of audio-instructed and video-instructed dispatcher-assisted cardiopulmonary resuscitation: a systematic review and meta-analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC8812740/) | Annals of medicine | 2022-12 | systematic_review_meta_analysis | global | general | cc_by | acquired |
| [A retrospective cohort study on impact of Covid-19 outbreak on out-of-hospital cardiac arrest (OHCA) in Telangana, India: mortality trends, contributing factors, and research imperatives](https://pmc.ncbi.nlm.nih.gov/articles/PMC12369094/) | BMC public health | 2025-08 | retrospective_cohort | india | general | cc_by | acquired |
| [Differences in self-reported health between cardiac arrest survivors with good cerebral performance and survivors with moderate cerebral disability: a nationwide register study](https://pmc.ncbi.nlm.nih.gov/articles/PMC9274516/) | BMJ open | 2022-07 | observational_study | global | adults | cc_by | acquired |
| [Adult Basic Life Support: 2020 International Consensus on Cardiopulmonary Resuscitation and Emergency Cardiovascular Care Science With Treatment Recommendations](https://pubmed.ncbi.nlm.nih.gov/33084391/) | Circulation | 2020-10-20 | consensus_statement | global | adults | metadata_only | metadata_only |
| [Part 3: Adult Basic and Advanced Life Support: 2020 American Heart Association Guidelines for Cardiopulmonary Resuscitation and Emergency Cardiovascular Care](https://pubmed.ncbi.nlm.nih.gov/33081529/) | Circulation | 2020-10-20 | clinical_practice_guideline | united_states | adults | metadata_only | metadata_only |
| [Part 7: Adult Basic Life Support: 2025 American Heart Association Guidelines for Cardiopulmonary Resuscitation and Emergency Cardiovascular Care](https://pubmed.ncbi.nlm.nih.gov/41122888/) | Circulation | 2025-10-21 | clinical_practice_guideline | united_states | adults | metadata_only | metadata_only |
| [Gender disparities among adult recipients of layperson bystander cardiopulmonary resuscitation by location of cardiac arrest in Pan-Asian communities: A registry-based study](https://pmc.ncbi.nlm.nih.gov/articles/PMC8850341/) | EClinicalMedicine | 2022-02 | observational_study | global | adults | cc_by | acquired |
| [2022 ESC Guidelines for the management of patients with ventricular arrhythmias and the prevention of sudden cardiac death](https://pubmed.ncbi.nlm.nih.gov/36017572/) | European heart journal | 2022-10-21 | clinical_practice_guideline | europe | adults | metadata_only | metadata_only |
| [Population-level association of layperson cardiopulmonary resuscitation training with survival after out-of-hospital cardiac arrest: a systematic review and meta-analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC13558224/) | Frontiers in public health | 2026-08 | systematic_review | global | general | cc_by | acquired |
| Indian Resuscitation Council guidance | Indian Resuscitation Council | — | not_acquired | india | general | blocked_access | blocked |
| [Indian Society of Electrocardiology Position Statement on Improving CPR Awareness in the Indian Public](https://pmc.ncbi.nlm.nih.gov/articles/PMC13751137/) | Indian heart journal | 2026-09 | position_statement | india | general | cc_by | acquired |
| [Epidemiology of sudden cardiac death in rural South India - insights from the andhra pradesh rural health initiative](https://pmc.ncbi.nlm.nih.gov/articles/PMC3128815/) | Indian pacing and electrophysiology journal | 2011-07 | population_cohort | india | adults | cc_by | acquired |
| [Sudden cardiac death in South India: Incidence, risk factors and pathology](https://pubmed.ncbi.nlm.nih.gov/27924759/) | Indian pacing and electrophysiology journal | 2016-07 | observational_study | india | adults | blocked_licence | metadata_only |
| [Experiences, challenges, and best practices of dispatcher-assisted cardiopulmonary resuscitation: a scoping review](https://pmc.ncbi.nlm.nih.gov/articles/PMC12476418/) | Internal and emergency medicine | 2025-09 | scoping_review | global | general | cc_by | acquired |
| [ILCOR consensus documents (website)](https://www.ilcor.org/) | International Liaison Committee on Resuscitation | — | not_acquired | global | general | blocked_licence | blocked |
| [Sudden cardiac death-update](https://pmc.ncbi.nlm.nih.gov/articles/PMC7751746/) | International journal of legal medicine | 2021-03 | narrative_review | global | general | cc_by | acquired |
| [Public Awareness of Automated External Defibrillator Locations](https://pmc.ncbi.nlm.nih.gov/articles/PMC11581478/) | JAMA network open | 2024-10 | cross_sectional_survey | united_states | adults | cc_by | acquired |
| [Sudden cardiac death: focus on the genetics of channelopathies and cardiomyopathies](https://pmc.ncbi.nlm.nih.gov/articles/PMC5556354/) | Journal of biomedical science | 2017-08 | narrative_review | global | general | cc_by | acquired |
| [Prevention of Sudden Death Related to Sport: The Science of Basic Life Support-from Theory to Practice](https://pmc.ncbi.nlm.nih.gov/articles/PMC6517904/) | Journal of clinical medicine | 2019-04 | narrative_review | global | general | cc_by | acquired |
| [CPR](https://medlineplus.gov/cpr.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Sudden Cardiac Arrest](https://medlineplus.gov/suddencardiacarrest.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Cardiac Arrest: Causes and Risk Factors](https://www.nhlbi.nih.gov/health/cardiac-arrest/causes) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Cardiac Arrest: Diagnosis](https://www.nhlbi.nih.gov/health/cardiac-arrest/diagnosis) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Cardiac Arrest: Symptoms](https://www.nhlbi.nih.gov/health/cardiac-arrest/symptoms) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Cardiac Arrest: Treatment](https://www.nhlbi.nih.gov/health/cardiac-arrest/treatment) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Cardiac Arrest: What Is Cardiac Arrest?](https://www.nhlbi.nih.gov/health/cardiac-arrest) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Defibrillators: How Do Defibrillators Work](https://www.nhlbi.nih.gov/health/defibrillators/how-do-defibrillators-work) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Defibrillators: Living With an ICD or WCD](https://www.nhlbi.nih.gov/health/defibrillators/living-with) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Defibrillators: What are Defibrillators?](https://www.nhlbi.nih.gov/health/defibrillators) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Defibrillators: What to Expect If You Need an ICD or WCD](https://www.nhlbi.nih.gov/health/defibrillators/what-to-expect) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Defibrillators: Who Needs a Defibrillator?](https://www.nhlbi.nih.gov/health/defibrillators/who-needs) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Defibrillators: Women and Defibrillators](https://www.nhlbi.nih.gov/health/defibrillators/women) | National Heart, Lung, and Blood Institute (NHLBI, NIH) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Interventions to improve the quality of bystander cardiopulmonary resuscitation: A systematic review](https://pmc.ncbi.nlm.nih.gov/articles/PMC6373936/) | PloS one | 2019-02 | systematic_review | global | general | cc_by | acquired |
| [The evidence supporting AHA guidelines on adult cardiopulmonary resuscitation (CPR)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11651587/) | PloS one | 2024 | evidence_review | global | adults | cc_by | acquired |
| [A comprehensive description of self-reported health and life satisfaction in cardiac arrest survivors](https://pmc.ncbi.nlm.nih.gov/articles/PMC8380367/) | Scandinavian journal of trauma, resuscitation and emergency medicine | 2021-08 | observational_study | global | adults | cc_by | acquired |
| [Impact of dispatcher-assisted cardiopulmonary resuscitation on neurologically intact survival in out-of-hospital cardiac arrest: a systematic review](https://pmc.ncbi.nlm.nih.gov/articles/PMC8147398/) | Scandinavian journal of trauma, resuscitation and emergency medicine | 2021-05 | systematic_review | global | adults | cc_by | acquired |
| [The effect of video-instructed versus audio-instructed dispatcher-assisted cardiopulmonary resuscitation on patient outcomes following out of hospital cardiac arrest in Seoul](https://pmc.ncbi.nlm.nih.gov/articles/PMC8324920/) | Scientific reports | 2021-07 | systematic_review_meta_analysis | global | general | cc_by | acquired |
| [The interaction effect of bystander cardiopulmonary resuscitation (CPR) and dispatcher CPR on outcomes after out-of-hospital cardiac arrest](https://pmc.ncbi.nlm.nih.gov/articles/PMC9793813/) | Scientific reports | 2022-12 | observational_registry_study | south_korea | adults | cc_by | acquired |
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
- `preventvital/knowledge/emergency.py`, `cardiac_arrest.py`, `safety.py`; tests `tests/knowledge/test_pr8_emergency.py`.
