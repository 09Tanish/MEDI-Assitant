# Ethics submission: preparation kit (CP-03)

> **Preparation only.** Nobody was recruited, no study was begun, nothing is approved. Every size, limit and deadline marked **proposed** comes from the
> developer. A clinician, a statistician, an ethics committee and a lawyer must check, change or reject it first.

The stages and the routes to a committee are in the [ethics plan](../../research/RESEARCH_ETHICS_PLAN.md). Text templates: [CONSENT_TEMPLATES.md](CONSENT_TEMPLATES.md).

## 1. What was read, what was not

| Source | State |
|---|---|
| [ICMR Ethical Guidelines for AI in Biomedical Research and Healthcare, 2023](https://www.icmr.gov.in/icmrobject/custom_data/pdf/Ethical-guidelines/Ethical_Guidelines_AI_Healthcare_2023.pdf) | **Read:** review section, consent (section 4), checklist (table 2) |
| ICMR National Ethical Guidelines 2017 | Not opened now; named by the 2023 text as the base for consent, waiver and compensation |
| [Medical Devices Rules 2017](https://www.iitm.ac.in/sites/default/files/Others/medicaldevicesrules2017.pdf) | **Relevant pages read** (copy, amendments not checked). A clinical investigation must be registered with the Clinical Trials Registry of India **before the first participant** (page 35). A study without permission is possible only for a *licensed* device and only if its data are not used for a licence (page 34): **PreventVital has no licence**, so this way looks closed if it is a device. Application: form MD-22 ([CDSCO](https://cdsco.gov.in/opencms/opencms/en/Medical-Device-Diagnostics/Medical-Device-Diagnostics/)). Whether it is a device: **open** [LEGAL] |
| [New Drugs and Clinical Trials Rules 2019](https://www.bits-pilani.ac.in/wp-content/uploads/NewDrugs_CTRules2019.pdf), clauses on health research | **Extract read.** A committee for health research registers with the authority of the Department of Health Research; its records follow the ICMR guidelines |
| DPDP Act 2023 and Rules 2025 | [Official summary](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf) read, not the rules. Leak: tell the persons without delay, in plain words. Complaints of persons: answer within 90 days (corrected in [Phase 16](../../regulatory/phase16/PRIVACY_AND_DATA_PROTECTION.md), where act and rules were read). Main duties from May 2027 ([gap assessment](../../security/DPDP_GAP_ASSESSMENT.md)) [LEGAL] |
| Mental Healthcare Act 2017, telemedicine guidelines 2020, clinical trials registry (CTRI), CERT-In | Not read for this kit. A professional must say what applies [LEGAL] |

## 2. Which application, when

| Stage | Expected route (committee decides) |
|---|---|
| S1 | Ask the committee whether staff-only tests need anything |
| S2 | **Approval is needed for old data too** (ICMR 2023, 4.2 vi). A waiver of consent must be asked for; it is possible only with less than minimal risk (4.2 vii) |
| S3 | Approval or exemption: clinicians are participants |
| S4 | Approval with written consent |
| S5 | Full committee; registration before the first person; possibly permission of CDSCO |

## 3. Checklist of the application

Order of the ICMR 2023 checklist. **Ready** means: a draft exists that a professional can correct.

| # | Asked for | Where | State |
|---:|---|---|---|
| 1 | Objectives, what the tool does | [Protocol](PILOT_PROTOCOL.md), [intended use](../INTENDED_USE.md) | Draft |
| 2 | Technology | [Architecture](../../architecture/PHASE13_INTEGRATION_DEPLOYMENT.md). Rules and search; a language model is not used in the proposed scope | Draft |
| 3 | Funding, conflicts of interest | Form A of the [reviewer kit](../phase14/REVIEWER_KIT.md) | **Owner** |
| 4 | Credentials of the team | – | **Missing: no team** |
| 5 | Kind of participants | Protocol, 4 | Draft |
| 6 | Recruitment, fairness | Protocol, 4 and 5 | Draft |
| 7 | Risks and what is done | Section 4 below; [hazards](../phase14/HAZARD_ASSESSMENT.md) | Draft, not judged |
| 8 | Treatment of injury | [Safety plan](SAFETY_PLAN.md), 8 | **Missing: who pays** |
| 9 | Benefits | Section 4 below | Draft |
| 10 | Evidence for accuracy | Phase 14 studies | **Missing: none has run** |
| 11 | Validation | [Phase 14 protocols](../phase14/MASTER_PROTOCOL.md) | Plan only |
| 12 | Complaints, accountable persons | – | **Missing: nobody named** |
| 13 | Watching for harm | Safety plan | Draft |
| 14 | Data: source, storage, access | Section 5 below, [privacy](../../security/DATA_PRIVACY.md) | Draft |
| 15 | Consent: kind, who takes it, withdrawal | [Templates](CONSENT_TEMPLATES.md) | Draft |
| 16 | Right to be forgotten | Section 6 below | Draft |
| 17 | People in the loop | Safety plan, 3 | Draft; function missing |

Also: investigator's CV and training, site agreement, insurance, budget, statistician's signature, data agreements, registration number, all texts in all languages of participants with proof of the translation. **None exists.**

## 4. Risks and benefits, in plain words

| Risk | Today | Protection in the study |
|---|---|---|
| A crisis is not recognized | **Happens in the developer's test** ([figures](../../evaluation/EMERGENCY_FIGURES.md)) | Not begun before it is solved; person on duty; card with numbers |
| Someone believes to be healthy and waits | Not measured | Measured (secondary 2); safety talk |
| A value is read wrongly | Rare in developer's tests, not measured on real reports | S2 first; paper report counts; photos off |
| Worry | Not measured | Support, call |
| Data are seen by others | No independent security test | Test before S5; few data |
| Pressure to take part, because the doctor asks | – | Coordinator asks; care does not change |

**Benefit for the participant:** perhaps none. A better understanding of the own report is what is being tested, not promised.

## 5. As few data as possible

| Data | Needed for | Who sees them |
|---|---|---|
| Name, phone, trusted person (optional) | Calls, safety | Coordinator, doctor on duty. **On a list apart from the study data** |
| Study number, age in bands, sex, reading level, long-term illness yes/no, site | Groups | Analysts |
| Own reports and readings | The service itself | Participant only; judges see a copy without identity **only with separate consent** |
| Chats | Safety | Participant; clinician of the study with separate consent, each look logged |
| Events | Safety | Officer, judges, board |

Not collected: Aadhaar, address, caste, religion, income, employer, contacts, location, advertising identifiers. Nothing goes to outside AI, translation or measuring services.

**Removing identity.** At the source, before data reach the project: name, dates of birth, contact data, all numbers of patient, sample, invoice, doctor; bar codes; signatures; stamps; file properties. Dates are
shifted by one secret number of days for each person. A second person checks a sample of 10%, at least 50; one miss: all are done again. **Free text and rare illnesses can still identify somebody**, so these data are never public. Every request for
them is decided by the committee.

## 6. Keeping and deleting

| What | Proposed | Who decides |
|---|---|---|
| Own records in the service | Until the participant deletes, or 30 days after the end, after an offer to download | Participant |
| List of names and numbers | Until the last safety question is closed, at most 12 months after the end | Investigator |
| Consent forms, events, study data without identity | The time that the rules and the committee ask for: **not verified** [LEGAL] | Institution |
| Backups | Deleted data disappear with the oldest backup. This time is told to the participant | Technical person |

**Leaving:** at any time, with one sentence, without a reason and without loss of care. The person chooses: stop only, or stop and delete. Anonymous results already analysed cannot be taken out, and safety events are kept in
the shortest form the rules ask for. Both are said **before** consent.

## 7. For the committee: the questions that matter most

1. Are the crisis limits of P-11 strict enough to let anybody use the service alone at night?
2. May a clinician read chats, and how is that explained?
3. Is it fair to begin in English only?
4. Is one call a day after an event enough?
5. Who is responsible if the service shows 112 and the person does not call?
