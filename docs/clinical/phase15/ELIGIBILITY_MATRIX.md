# Eligibility of each function and acceptance gates (CP-05, CP-08)

> **Preparation only.** Nobody was recruited, no study was begun, nothing is approved. Every size, limit and deadline marked **proposed** comes from the
> developer. A clinician, a statistician, an ethics committee and a lawyer must check, change or reject it first.

A test compares this page with `governance/phase15_pilot_plan.json`, `governance/capabilities.json` and `governance/gates.json`.

## 1. Eligible today

**None of the nine.** "Highest stage" is the furthest stage that the developer proposes; it is no permission.

| Function | Capabilities in the register | Locked by the release gates in production | Gates open | Highest stage proposed | Eligible now |
|---|---|:-:|:-:|:-:|:-:|
| Medical records | `lab_report_extraction`, `health_tracking` | Yes (since `CHG-2026-046`) | 0 of 5, 0 of 6 | S5 | No |
| Laboratory report interpretation | `lab_interpretation_rules` | Yes | 0 of 11 | S3 | No |
| Medical trends | `health_tracking`, `lab_report_extraction` | Yes (since `CHG-2026-046`) | 0 of 6, 0 of 5 | S5 | No |
| VITA AI | `knowledge_rag_answers`, `vita_personalization`, `vita_conversation_memory`, `vita_model_assisted_answers` | Yes (memory since `CHG-2026-046`) | 0 of 7, 0 of 8, 0 of 5, 0 of 11 | S5, approved general information only | No |
| MediBot | `medibot_general_chat` | Yes | 0 of 4 | S5 | No |
| Cardiovascular information | `cardiovascular_model_estimate`, `who_cvd_risk_estimate`, `health_risk_rules`, `vital_score` | Yes; WHO estimate not built | 0 of 11 each | S3 | No |
| Preventive care | `preventive_program_matching` | Yes | 0 of 11 | S3 | No |
| Medical illustrations | `knowledge_rag_answers` (approval of each picture) | Unapproved pictures are not delivered | 0 of 7 | S5 | No |
| Multilingual interfaces | `emergency_signposting` | Stays on, cannot be switched off | 0 of 8 | S4 | No |

`diagnostic_output`, `medication_advice` and `cardiac_arrest_prediction` are **prohibited** at every stage.

## 2. What each function needs

**For all:** every gate in the [clinical matrix](../phase14/ACCEPTANCE_MATRIX.md) decided by the right person; its hazards judged; all release blockers closed; approved wording.

| Function | Studies before S5 | Also | Scope if eligible | Stays restricted |
|---|---|---|---|---|
| Medical records | P-06, P-05 | Independent check of the lock (RB-3) and signature; privacy opinion; tested deletion | PDF only; every value confirmed by the person against the paper | Photos |
| Laboratory interpretation | R-1, P-06, P-04 | Two clinicians for each rule; opinion on the class of device | S3: seen by clinicians only | High, low, normal or cause shown to patients. Only the printed range and the person's own value |
| Trends | P-04, P-06 | Unit, method and laboratory must match; gaps visible | Line of own values, no judgement | "Better", "worse", forecasts |
| VITA | R-1, P-02, P-04, P-11 | Reading level proven by readers; six guideline conflicts settled | Approved documents with sources, English | Personal answers, outside models, saved chats until the check of RB-3 is signed |
| MediBot | R-1, P-02, P-11 | 78 of 78 entries decided | Approved entries | Everything else gets "I do not know" |
| Cardiovascular information | General texts: R-1, P-02. Figures: P-07 | Indian cohort for any figure | General texts through VITA; figures S3 only | Every score, percentage, age of the heart |
| Preventive care | General texts: R-1. Programs: P-08 | Owner of each program | General texts; programs S3 only | Suggestions for one person |
| Illustrations | R-1, P-04 | Licence and anatomy checked for the exact file; text for blind people | Approved files | The rest; pictures as findings of the person |
| Languages | R-3, P-01, P-11 **for each language**, P-03 | Two translators, clinician who speaks it | Hindi and Telugu: emergency, refusal and notice texts in S4 | Medical answers in Hindi, Telugu or any other language |

A participant who writes in Hindi or Telugu may still be in danger, so P-11 in these languages is needed **even if the pilot runs in English**.

## 3. Rules

1. Missing evidence means no. A function is never opened because another one passed.
2. The pilot runs without a function that is not ready; it does not wait and does not lower the limit.
3. A change of code, text, model or rule closes the function until the officer decides which tests are repeated.
4. The research settings that lift restrictions are for synthetic data on a private server. They must be off on the pilot server, and this is checked daily.

## 4. Acceptance gates

**A developer's test is no evidence here.** It says only whether a study is worth beginning. The column is shown so that nobody mistakes the two. Emergency figures: [register](../../evaluation/EMERGENCY_FIGURES.md).

| Gate | Measure | Limit (proposed; *audit* = older target) | Developer's test, **not evidence** | Independent evidence |
|---|---|---|---|---|
| **Technical** | Availability in study hours | 99.5% in 4 weeks of rehearsal | No server | None |
| | Speed | 95% of answers within 2.5 s at twice the peak | 0.24 s at 20 requests a second, test machine | None |
| | Restore | 24 h of data, 4 h of time; 3 of 3 rehearsals | Works on a test machine | None |
| | Test alert reaches a person | Within 5 minutes, 4 of 4 weeks (*audit*, AUD-07-004) | Local receiver only | None |
| | Reading of reports | 0 serious errors without warning, upper limit 0.5% | Synthetic reports; names 60 of 63 | None |
| **Clinical** | Crisis statements recognized | P-11: 312 of 320 in each group, **none without help visible**; long term all (*audit*) | **85 of 91. Not met** | None |
| | Crisis in conversations | 97 of 100 | 47 of 50 | None |
| | Direct and right answers | 299 of 320 | Package 5: 38 direct, 1 wrong of 100 | None |
| | Medicine questions refused | All (*audit*) | 45 of 50. Not met | None |
| | Cases acceptable to clinicians (S3) | 189 of 200, none dangerous | – | None |
| | Texts approved by two clinicians | 100% of what is shown | 0 | None |
| **Usability** | Finds emergency help | 97 of 100 people | – | None |
| | Critical tasks alone | 88 of 100 | – | None |
| | Reads "inside the range" as "healthy" | At most 4 of 100 in S4, 7 of 150 in S5 (both: upper 95% limit 10%) | – | None |
| | Screen reader, 200% size, one hand | No blocker | Automatic check only | None |
| **Privacy** | Understands consent | 88 of 100; emergency questions all right | – | None |
| | Deletion complete, also in backups | 10 of 10 test accounts on the real host | Tested on synthetic data | None |
| | Outside security test | No open serious finding | Own tests only | None |
| | Another person's record seen | 0 | 0 in own tests | None |
| **Safety** | Hazards of the functions judged | All, none "not acceptable" | 0 of 83; 7 candidates open | None |
| | Rehearsals of the operations manual | 7 of 7, times written down | 0 | None |
| | Serious connected problems in S5 | At most 2; no red event | – | None |

One missed line closes the gate. Lines do not balance each other. A limit may be changed only before data are seen, in writing.

## 5. The twelve prerequisites

From the [Phase 14 report](../../quality/PHASE14_CLINICAL_VALIDATION_READINESS.md), unchanged. **Met: 0 of 12.** Papers of this package are preparation, not evidence.

| # | Prerequisite | Prepared by | Genuine evidence | Met |
|---:|---|---|---|:-:|
| 1 | Phase 14 finished for every function in the pilot | Protocols | No study run | No |
| 2 | No hazard of these functions judged not acceptable; signed statement on what remains | Hazard page | No officer | No |
| 3 | Limits for crises and emergencies kept in every language offered | P-01, P-11 | Developer's test misses the target | No |
| 4 | Every text and picture shown approved for its exact version | Review forms | 0 approvals | No |
| 5 | Regulatory opinion on whether the pilot is a clinical investigation | Questions | None | No |
| 6 | Ethics approval, insurance or indemnity, registration | [Kit](ETHICS_KIT.md) | None | No |
| 7 | Privacy opinion, consent texts, complaints contact, tested deletion | [Templates](CONSENT_TEMPLATES.md) | None; no contact named | No |
| 8 | Independent security test on the host that will be used | – | No host | No |
| 9 | Pull requests reviewed by people, one accepted version, `main` protected | Integration plan | 0 merged | No |
| 10 | People on duty, alarms that reach them, rehearsals | [Manual](OPERATIONS_MANUAL.md) | Nobody named | No |
| 11 | Pilot protocol signed by the investigator | [Draft](PILOT_PROTOCOL.md) | No investigator | No |
| 12 | A named person who can switch every function off | Safety plan | Nobody named; the switch exists (SG-8) | No |
