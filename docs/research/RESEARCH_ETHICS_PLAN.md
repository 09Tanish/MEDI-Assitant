# Research ethics plan (Phase 9B)

Status key: **[VERIFIED]** in place · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]** · **[CLINICAL]/[LEGAL]**.

> No study has ethics approval, and no study has started. This plan describes what will be submitted. Guidance
> named here — the ICMR National Ethical Guidelines for Biomedical and Health Research Involving Human
> Participants (2017) and the New Drugs and Clinical Trials Rules 2019 where applicable — must be read in its
> current official form before submission; ICMR's site was not reachable from the development environment, so
> section references are not given **[LEGAL]**.

## 1. What is already true in the software [VERIFIED]

* Development and automated tests use synthetic data only; there is no real patient data in the repository
  (`tests/assurance/test_datasets.py` checks that no registered dataset is marked downloaded and that the
  registry forbids patient-level data in RAG).
* Report contents and chat text are never logged; sensitive chat persistence requires explicit consent (PR 1/3).
* Consent is never pre-selected; employer sharing is disabled.
* Research datasets are separated from the product: the dataset registry records access terms and
  `patient_level_data_in_repo: false` for every entry.

## 2. Ethics review pathway [PROPOSED]

| Study type (from `CLINICAL_STUDY_PROTOCOLS.md`) | Expected route |
|---|---|
| Developer-authored synthetic evaluation (current) | No human participants — no IEC review needed |
| Clinician labelling / reviewer agreement (P-09) | IEC to confirm exemption **[PENDING]** |
| Retrospective de-identified data (P-06, P-07) | IEC review; consent waiver justified by de-identification; data-use agreement with the data owner |
| Usability studies with participants (P-03 – P-05) | IEC review; written informed consent in the participant's language |
| Prospective/pragmatic studies (P-01 with real messages, P-08, P-10) | IEC review; CTRI registration; informed consent; safety monitoring plan |

## 3. Consent template elements [PROPOSED]

Purpose; what data and for how long; who sees it; that participation is voluntary and withdrawal has no
consequence for using MediBot; that the app does not diagnose; risks (privacy, distress from emergency scenarios)
and mitigations; contact for the investigator and the IEC; data-principal rights under the DPDP Act 2023 (access,
correction, erasure, grievance) **[LEGAL]**; language and literacy accommodations (read-aloud consent with a
witness where needed).

## 4. Vulnerable participants [PROPOSED]

Children, pregnant women and people in crisis are not recruited for the planned studies. Scenarios involving
self-harm are written, not elicited; any participant who discloses distress is given Tele-MANAS 14416 and the
study's support contact.

## 5. Data protection in research [PROPOSED]

De-identification before data leave the source; processing in an access-logged environment; no copying into the
product database or the RAG index; deletion at the end of the retention period; breach handling via
`docs/safety/INCIDENT_RESPONSE.md` and the DPDP breach-notification duty **[LEGAL]**.

## 6. Conflicts of interest

Investigators who develop PreventVital declare that interest; outcome assessment and adjudication are done by
people independent of the development team (mirrors the `independent_of` rule on release gates).
