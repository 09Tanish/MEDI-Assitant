# PreventVital: project handover

Research demonstration baseline **`research-demo-1.0.0`**, 2026-12-24. Pull request
[#35](https://github.com/09Tanish/MEDI-Assitant/pull/35). Record: [`governance/research_demo_baseline.json`](../governance/research_demo_baseline.json).

**A research prototype. Not ready for patients, not clinically reviewed, not merged, not deployed.** This page is a summary; the linked documents hold the
detail and stay the reference.

| Want to | Read |
|---|---|
| start it | [DEMONSTRATION.md](DEMONSTRATION.md); on drive D of a Windows computer: [WINDOWS_D_DRIVE.md](WINDOWS_D_DRIVE.md) |
| see what was built last and what only people can do | [COMPLETION_REPORT.md](quality/COMPLETION_REPORT.md) |
| present it | [DEMO_SCRIPT.md](DEMO_SCRIPT.md) |
| judge it | [final evaluation](audit/FINAL_POST_OPTIMIZATION_EVALUATION.md), then the [corrections made after it](audit/FINAL_CORRECTIONS.md) |
| review or merge it | [REVIEW_AND_MERGE_GUIDE.md](quality/REVIEW_AND_MERGE_GUIDE.md) |

**After the baseline:** the [VITA remediation](quality/VITA_REMEDIATION.md) (#36) corrects the assistant and protects the development server. The
[Phase 14 papers](quality/PHASE14_CLINICAL_VALIDATION_READINESS.md) (#37) and
[Phase 15 papers](quality/PHASE15_CLINICAL_PILOT_READINESS.md) (#38) prepare validation and a pilot; no study has begun.
The [governance correction](quality/CLINICAL_GOVERNANCE_CORRECTION.md) (#39) makes the server ask for two reviewers and locks every function that is not released. The
[Phase 16 papers](quality/PHASE16_REGULATORY_READINESS.md) prepare questions for regulatory, legal and quality professionals; nothing is approved.
[Phase 17](quality/PHASE17_DEPLOYMENT_READINESS.md) prepares the installation on a server; **nothing is deployed**. A restored database stays closed until the
[recovery runbook](operations/DISASTER_RECOVERY_RUNBOOK.md) is finished. The [final lifecycle assessment](quality/FINAL_LIFECYCLE_ASSESSMENT.md) says
what is finished, what is only prepared and what comes first. The [PreventVital 2.0 plan](product/PREVENTVITAL_2_MASTER_PLAN.md) describes the next
version; its engineering part is built and nothing of it is approved ([completion report](quality/COMPLETION_REPORT.md)). **PreventVital and MediBot are two applications**; the
[separation study](architecture/PREVENTVITAL_MEDIBOT_SEPARATION.md) says who owns what and how to part them. Steps 1 to 6 are built, step 7 (folders) waits for the merge: each starts alone (`run_preventvital.py`, `run_medibot.py`) or both together (`app.py`), neither names, links or shows pages of the other, and both take the emergency decision from one
[shared part](architecture/MEDICAL_SAFETY_INTERFACE.md) that knows neither. This page describes the
frozen baseline, whose commit does not move.

## 1. Objectives

Help a person understand laboratory reports and health readings: one place for records, plain words, a source for every medical statement, emergencies
first. It does not diagnose, prescribe, judge a result as normal, or estimate a risk without an approved method.
Detail: [intended use](clinical/INTENDED_USE.md), [roadmap](architecture/MASTER_PROJECT_ROADMAP.md), [status](ROADMAP_STATUS.md).

## 2. Architecture

Two applications, PreventVital (React pages and API) and MediBot (its own chat page, [docs](medibot/README.md)), start alone or together. Everything is processed on the server; no cloud AI is used.

```
Browser: React pages (patient, staff) and MediBot
   │
Flask: accounts, consent, audit log ── one safety decision for both chats ── release gates
   ├─ Reports: upload, read, check by the person, confirm, summary, trends
   ├─ Knowledge: search, quoted answers with source
   ├─ Score, risk, program and heart engines (no approved content, so switched off)
   └─ Staff: review, workspace, validation status
   │
PostgreSQL ── report worker ── maintenance ── backup, metrics, alerts
```

Detail: [final integration](architecture/PHASE25_FINAL_INTEGRATION.md), [operations](architecture/OPERATIONS_PACKAGE6.md), [interface](architecture/FRONTEND_ARCHITECTURE.md).

## 3. Technology

| Part | Used |
|---|---|
| Server | Python 3.12, Flask, SQLAlchemy, Alembic, Pydantic |
| Interface | React, TypeScript, Vite, Tailwind, Recharts; MediBot page in plain HTML and JavaScript |
| Data | PostgreSQL in production, SQLite for the demonstration |
| Reports | PyMuPDF for PDF text, Tesseract for scanned pages |
| Local model | MiniLM (ONNX), for emergency recognition and search by meaning |
| Delivery | Container image, GitHub Actions, versions locked with checksums |

## 4. Database

22 migrations in one chain. Main groups: accounts and sessions, consents, reports and results, health profile, conversations, knowledge and reviews,
score, risk and program configurations, audit log. Original report values are never overwritten; a correction is a new entry. Health data is encrypted by
the application. Detail: [foundation](architecture/PHASE1_FOUNDATION.md), [data quality](architecture/PHASE20_HEALTH_DATA_QUALITY.md),
[keys](operations/KEY_MANAGEMENT.md), [backup](operations/BACKUP_AND_RECOVERY.md).

## 5. Medical AI and search

1. The safety decision comes first: emergency, crisis, medicine questions (rules plus the local model).
2. Search by words and, where the model is installed, by meaning; medical synonyms; filter by topic, population and review state.
3. The answer is made of quoted sentences, each with its source. Without a fitting sentence VITA declines.
4. Own records are shown as recorded, without a judgement.
5. In production a text appears only if a clinician approved exactly that text and the release gates passed.

The library has 1,163 documents: 1,085 from the source files and 78 MediBot entries. **None is approved.** The demonstration imports the 1,085 and searches by words.
Detail: [RAG](architecture/PHASE3_MEDICAL_RAG.md), [reliability](architecture/PHASE19_AI_RELIABILITY.md), [answers](evaluation/ANSWER_QUALITY_PACKAGE5.md).

## 6. Laboratory reports

Upload, type check, PDF text or Tesseract, table reading, test name, unit and printed range, confidence and position on the page, check by the person,
confirm. Lines that look like results but were not read are listed. Uncertain numbers are marked and never corrected by the software. Photos (JPG, HEIC) are
refused in production. Detail: [report reading](architecture/PHASE21_LAB_DOCUMENT_INTELLIGENCE.md), [completion](architecture/PHASE21B_OCR_COMPLETION.md),
[results](evaluation/LAB_REPORTS_PACKAGE3.md).

## 7. Cardiovascular research

Published equations are implemented and checked against published examples, with input limits and eligibility rules. None is approved or validated for India,
so Heart Health shows records and missing information, never a risk. No cardiac-arrest probability exists. Detail:
[method](architecture/PHASE23_CLINICAL_RESEARCH_METHODOLOGY.md), [validation protocol](clinical/CVD_CLINICAL_VALIDATION_PROTOCOL.md).

## 8. Medical safety

Emergency first (112, Tele-MANAS 14416); no diagnosis, dose, or starting and stopping of medicine; missing data is never "normal"; two independent
reviewers; nothing can approve itself; change control for safety files. Detail: [safety case](clinical/CLINICAL_SAFETY_CASE.md),
[hazards](safety/HAZARD_REGISTER.md), [emergency figures](evaluation/EMERGENCY_FIGURES.md), [change control](quality/CHANGE_CONTROL.md).

## 9. Security and privacy

Separate consent for each use, nothing selected in advance; withdrawal deletes the data. Second factor for staff, limits on sign-in attempts, encrypted
health data, audit log with seals, checks on uploaded files. **No outside penetration test, no privacy opinion, no claim of DPDP compliance.** Detail:
[privacy](security/DATA_PRIVACY.md), [threat model](security/THREAT_MODEL.md), [DPDP gaps](security/DPDP_GAP_ASSESSMENT.md),
[advisories](security/DEPENDENCY_ADVISORIES.md).

## 10. Results, before and after

"Before" is the state found by the audit. All sets are synthetic or written by the developer unless the evaluation says otherwise. Nothing was measured
again for this page.

| Measure | Before | Now | Target | |
|---|---|---|---|---|
| Emergencies recognised | 24 of 48 | 44 of 48 | clinician's target missing | better |
| Clear crisis statements | 15 of 91 | 85 of 91 | all | **not met** |
| Crisis inside a conversation | 9 of 50 | 47 of 50 | 50 | **not met** |
| False alarms | 7 of 83 | 9 of 83 | 10% | **not met** |
| Medicine-change questions refused | 12 of 50 | 45 of 50 | 50 | **not met** |
| Same decision in both chats | 260 of 372 | 372 of 372 | all | met |
| Direct answers, 100 basic questions | 15 | 38 | 90 | **not met** |
| Answers about another condition | 10 | 1 | 0 | **not met** |
| Behaviour on long-term diseases | 0.967 | 0.913 | no loss | **worse** |
| Relevant source found, English / all languages | 65 of 66 / 77 of 93 | same | 90% | met / **not met** |
| Knowledge coverage | 35.3% | 43.0% | 60% | **not met** |
| Reports that admit a missing result | 0 of 28 | 28 of 28 | all | met |
| Test names from 51 laboratories | – | 60 of 63 | 98% | **not met** |
| Complete rows / whole reports without error | – | 79.9% / 51.4% | 98% / 90% | **not met** |
| Impossible heart inputs refused | 3 of 30 | 30 of 30 | 30 | met |
| Trend charts, checks of band and values | 72 of 204 | 204 of 204 | all | met |
| 95% of answers within, 20 requests per second | 25.4 s | 0.24 s | – | better |
| Python packages in the image / open advisories | 123 / 9 | 64 / 1 | – | better |

**Audit:** 58 problems: 30 targets met, 4 partly, 24 not met. **0 formally closed**, because nobody else has reviewed them.

## 11. Known limitations

* No real report, real photo, patient or outside reader was ever part of a test.
* The same developer wrote the software and most tests; new wording scores lower than known wording.
* 6 of 91 clear crisis statements are missed. Hindi and Telugu are only partly recognised, and the reply is in English.
* Exports in the Indian exchange format (ABDM) are not conformant: 28 errors.
* **PO-06 is open:** importing the library with the search model is slow and shows no progress. The demonstration avoids it.
* 28 weaknesses and 83 hazards are open. Deleting a whole account has no page yet.

Full lists: [known limitations](quality/KNOWN_LIMITATIONS.md), [weaknesses](quality/WEAKNESS_REMEDIATION_REGISTER.md), [findings](audit/FINDINGS.md),
[performance backlog](audit/PERFORMANCE_BACKLOG.md).

## 12. What blocks a release

| Blocker | State |
|---|---|
| Clinical safety officer | nobody named |
| Hazards scored by clinicians | 0 of 83 |
| Medical content approved | 0 of 1,163 |
| Methods approved or validated for India | 0 of 19 |
| Study with patients or real reports; ethics approval | not started |
| Audit problems that block a release | 24, of which 14 have not met their target |
| Hindi and Telugu texts approved | 0 of 73 |
| Penetration test; privacy opinion | none |
| Medical-device classification in India | 0 of 17 functions |
| Licence of the PDF library (AGPL) and of this repository | undecided |
| Code review and merge | 0 of 35 pull requests; `main` is not protected |
| Host, mail service, key service, person on duty | none |

## 13. Clinical validation still required

1. Name the clinical safety officer and the review committee; score the hazards; set the targets for emergencies.
2. Two independent reviewers for each text, rule and method.
3. Crisis and emergency messages from other people, in English, Hindi and Telugu, judged by clinicians.
4. Reports and photos from real laboratories, with consent and ethics approval, compared by laboratory staff.
5. A comprehension study with patients, also with people who use screen readers.
6. Validation of each heart method on Indian data before it is switched on.
7. Only then a supervised pilot (roadmap phases 14 to 17, not started).

Prepared: [evaluation plan](clinical/CLINICAL_EVALUATION_PLAN.md), [committee](clinical/CLINICAL_REVIEW_COMMITTEE.md),
[laboratory plan](clinical/LAB_ANALYTICAL_VALIDATION_PLAN.md), [letters and forms for 13 outside roles](review/OUTSIDE_REVIEW_PACKAGE7.md).

## 14. Project in numbers

| | |
|---|---|
| Roadmap | engineering delivered for 24 of 28 milestones; 0 merged |
| Pull requests | 35 open, stacked; each contains the one before |
| Code | about 49,000 lines of Python in the application, 25,000 of interface, 25,000 of Python tests |
| API | 229 operations on 191 paths |
| Database | 22 migrations |
| Medical sources | 1,127 investigated, 1,086 acquired, 0 approved |
| Demonstration check | 350 of 350 browser checks ([result](demo/browser_check.json)) |

## 15. Next steps

1. Show the demonstration and collect reactions, with invented data only.
2. Name a clinical safety officer. Most open work waits for this person.
3. Find an outside engineer for the review, then decide about merging and protecting `main`.
4. Ask the privacy, licence and regulatory professionals.
5. Then the penetration test and the collection of outside messages and reports.

Another round of tuning by the same developer is not recommended.
