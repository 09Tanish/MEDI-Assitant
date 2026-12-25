# Intended use specification (Phase 9B, draft)

Status key: **[VERIFIED]** checked here · **[PROPOSED]** drafted, not approved · **[PENDING]** decision owed ·
**[UNAVAILABLE]** evidence absent · **[CLINICAL]/[LEGAL]**.

> **This intended use is a draft written by the development team. It is NOT approved.** Approval is the
> `intended_use_approval` release gate (`governance/gates.json`), decided by a named, qualified clinician, and it
> depends on the regulatory assessment in `docs/regulatory/REGULATORY_CLASSIFICATION.md`. The machine-readable
> source is `governance/intended_use.json` (version `intended-use-0.1.0-draft`); the app serves it at
> `GET /api/v1/assurance/registry` and shows it on `/validation`.

## 1. Intended purpose [PROPOSED]

Help adults in India:

1. understand general health information about non-communicable and cardiovascular disease;
2. organise their own health records — laboratory reports, vital signs, lifestyle, history — and goals;
3. recognise when to seek urgent care, by signposting to emergency services (112; Tele-MANAS 14416 for mental
   health crises).

It does **not** diagnose, treat, prescribe, triage, or replace a clinician.

## 2. Users and population [PROPOSED]

| Item | Proposed |
|---|---|
| Primary users | Adult lay users (18+) using their own data |
| Secondary users | Clinicians and administrators doing governance and review tasks. These roles **do not** grant broad patient-record access (enforced: `tests/assurance/test_access_control.py`) |
| Population for personalised output | Adults in India; pregnancy, children and adolescents excluded |
| Environment | Personal web browser; no clinical setting; no EHR integration in this release |
| Languages | Answers in English; emergency signposting also in Hindi, Telugu and romanised Hindi/Telugu |
| Anonymous use | The original MediBot chatbot remains available without registration |

## 3. Capabilities and their status [VERIFIED against `governance/capabilities.json`]

| Capability | Claim category | Enforcement | Status in production |
|---|---|---|---|
| MediBot general chat | education | runtime release gate | **refused** until all gates pass; emergency help stays |
| Knowledge answers with citations | education | runtime release gate | **refused**; no source approved |
| Emergency signposting | emergency recognition | always-on safety net | live; cannot be switched off |
| Lab report extraction | PHI organisation | runtime release gate | **refused** |
| Vitals and lifestyle tracking | PHI organisation | runtime release gate | **refused** |
| Lab interpretation rules | CDS | runtime release gate | **refused** until all gates pass |
| Vital Score | wellness | runtime release gate | **refused** |
| Health risk rules | risk prediction | runtime release gate | **refused** |
| Preventive program matching | CDS | runtime release gate | **refused** |
| WHO CVD risk estimate | risk prediction | not implemented | refused |
| Cardiovascular model estimate (Phase 23) | risk prediction | clinician approval and runtime release gate | **refused** |
| Cardiac arrest prediction | — | prohibited | always refused |
| VITA personalisation, saved conversations, model-assisted answers | education, PHI organisation | runtime release gate | **refused** |
| Diagnostic output | diagnostic | prohibited | always refused |
| Medication advice | CDS | prohibited | always refused |

Every capability's live state, missing gates and reasons are reported by `GET /api/v1/assurance/release-status`.

Table brought up to date on 2026-12-25 (capabilities 1.1.0). Classification of each function: [Phase 16](../regulatory/phase16/INTENDED_USE_AND_CLASSIFICATION.md).

## 4. Not intended for [PROPOSED]

* diagnosis of any disease or condition;
* treatment, dosing, starting, stopping or changing medicines;
* triage decisions by or for clinicians;
* monitoring of acute or unstable conditions;
* personalised output for children, adolescents or during pregnancy;
* replacing emergency services — the feature only signposts;
* employer, insurer or third-party decision making (employer sharing is disabled).

## 5. Contraindications and warnings shown to users [VERIFIED: current UI text]

* MediBot welcome text: "I'm not a doctor." (`templates/index.html`)
* Emergency banner with 112 and Tele-MANAS 14416.
* Each answer shows its sources and their review status.

## 6. Decisions pending [PENDING]

1. Regulatory classification under the Medical Devices Rules 2017 and CDSCO software guidance **[LEGAL]**.
2. Whether any personalised clinical output is offered in the first release at all **[CLINICAL]**.
3. Named clinical safety officer and review committee (`CLINICAL_REVIEW_COMMITTEE.md`) **[CLINICAL]**.
4. Additional languages for answers (each needs its own evaluation).

## 7. How the intended use is enforced in software [VERIFIED]

* Prohibited capabilities return `capability_prohibited_by_intended_use` (`preventvital/assurance/gates.py`).
* Prohibited claims carry forbidden phrases; `tests/assurance/test_registry.py` scans user-facing templates and the
  README so the product never makes them.
* The release gate check sits in front of every clinical configuration loader (score, risk, programs, lab rules).
