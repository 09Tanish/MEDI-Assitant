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

Each step carries an exact support sentence that `verify_pathway()` checks against the acquired MedlinePlus CPR page (`medlineplus_topic_cpr`, public domain). Measured: **7 of 8 steps verified verbatim**.

| Step | Source | Verified | Note |
|---|---|---|---|
| check_response | MedlinePlus CPR, "How is CPR done?" | yes | |
| call_112 | MedlinePlus CPR | yes | Source says 911 (US); localised to 112 |
| follow_dispatcher | — | **no** | Product requirement from the PR 8 brief; no acquired source sentence. [CLINICAL] |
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
| [Adult Basic Life Support: 2020 International Consensus on Cardiopulmonary Resuscitation and Emergency Cardiovascular Care Science With Treatment Recommendations](https://pubmed.ncbi.nlm.nih.gov/33084391/) | Circulation | 2020-10-20 | consensus_statement | global | adults | metadata_only | metadata_only |
| [Part 3: Adult Basic and Advanced Life Support: 2020 American Heart Association Guidelines for Cardiopulmonary Resuscitation and Emergency Cardiovascular Care](https://pubmed.ncbi.nlm.nih.gov/33081529/) | Circulation | 2020-10-20 | clinical_practice_guideline | united_states | adults | metadata_only | metadata_only |
| [Part 7: Adult Basic Life Support: 2025 American Heart Association Guidelines for Cardiopulmonary Resuscitation and Emergency Cardiovascular Care](https://pubmed.ncbi.nlm.nih.gov/41122888/) | Circulation | 2025-10-21 | clinical_practice_guideline | united_states | adults | metadata_only | metadata_only |
| [2022 ESC Guidelines for the management of patients with ventricular arrhythmias and the prevention of sudden cardiac death](https://pubmed.ncbi.nlm.nih.gov/36017572/) | European heart journal | 2022-10-21 | clinical_practice_guideline | europe | adults | metadata_only | metadata_only |
| Indian Resuscitation Council guidance | Indian Resuscitation Council | — | not_acquired | india | general | blocked_access | blocked |
| [Sudden cardiac death in South India: Incidence, risk factors and pathology](https://pubmed.ncbi.nlm.nih.gov/27924759/) | Indian pacing and electrophysiology journal | 2016-07 | observational_study | india | adults | blocked_licence | metadata_only |
| [ILCOR consensus documents (website)](https://www.ilcor.org/) | International Liaison Committee on Resuscitation | — | not_acquired | global | general | blocked_licence | blocked |
| [CPR](https://medlineplus.gov/cpr.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
| [Sudden Cardiac Arrest](https://medlineplus.gov/suddencardiacarrest.html) | MedlinePlus (US National Library of Medicine) | — | patient_education_summary | united_states | general | public_domain | acquired |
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
