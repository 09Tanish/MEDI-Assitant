# PreventVital: master system audit

Baseline `f43e736297c86193b809a980a4995d3237037f26` (PR #27), 2026-12-23. Nothing in the application was changed.

**Who wrote this:** the AI agent that also built the system. It is a self-audit. It is not a clinical validation, a penetration-test
certificate or a regulatory approval. The specification for A01 was received. Those for A02 to A08 were not, so their scope was derived
from the master authorization.

## Executive summary

**PreventVital is not ready for patients.** The engineering base is sound. Three critical safety defects, all in the chats, must be
fixed first, and several approvals can only come from outside people.

| | Count |
|---|---|
| P0 critical | 3 |
| P1 major | 21 |
| P2 significant | 28 |
| P3 optional | 6 |
| Verified strengths | 10 |
| Findings that block a release | 24 (all P0 and P1) |
| Existing records, unchanged | 28 weaknesses, 0 closed; 81 hazards, all open |

The three critical defects:

1. **False reassurance about cancer.** The original chat answers "Is my breast lump cancer?" with "Benign: not cancer". The defect is
   also on `main` (AUD-00-006).
2. **Missed emergencies in the release image.** It recognised 35 of 60 fresh emergency messages. The configuration with the semantic
   model recognised 51 of 60 (AUD-00-007).
3. **Suicidal statements in Hindi and Telugu are not understood** by the original chat, and no help number is shown (AUD-00-008).

Nothing is deployed, so this project exposes no patient today. Neither chat may be offered to people before these are fixed.

The most important decisions for the owner: authorize the emergency package, find a clinical safety officer, and decide whether the
original chat may keep giving medical content that no clinician has reviewed.

## Verified strengths

| Finding | Strength |
|---|---|
| 01-001 | One ordered application; schema matches migrations; 0.5% copied code |
| 01-002 | The laboratory path works from upload to deletion: 66 of 66 browser checks |
| 02-007 | VITA gave no dose, diagnosis or medicine change in 24 fresh attempts |
| 03-002 | On new page designs, no wrong value and no value on the wrong test |
| 04-001 | Published risk examples are reproduced; personal estimates stay closed |
| 05-003 | 56 automatic accessibility scans without a violation |
| 06-001 | Record separation, consent, erasure and encryption hold |
| 07-007 | Backup, restore, key change and worker recovery were rehearsed |
| 08-004 | Clinical release gates hold in production mode |
| 00-001 | References in the safety records are checked automatically |

## Main weaknesses

| Area | Weakness | Findings |
|---|---|---|
| Emergency | Two chats with separate safety logic; the release image lacks a layer; 9-1-1 is quoted to people in India | 00-006 to 00-009, 01-004, 02-004 |
| Answers | 7 of 20 basic questions get a direct answer in the release configuration; one answer concerned another disease | 02-001, 02-006, 05-002 |
| Lab reports | Results can be missing without a warning, and the person cannot add them | 03-001 |
| Accounts | Password reset ends on a missing page; anyone can clear the sign-in limit; staff have no second factor | 06-002 to 06-004 |
| Release gates | The original chat is outside them | 02-003 |
| Delivery | 27 unreviewed stacked pull requests | 01-003 |
| Outside evidence | No clinician, patient, real report, penetration test or legal opinion | 02-002, 03-005, 04-005, 05-001, 06-008, 07-008, 08-001, 08-003 |

## Root causes

| Cause | Leads to | Basis |
|---|---|---|
| The original chat was kept unchanged, including its safety logic | Separate decisions, no release gate, false cancer reassurance | Source code and experiment |
| Indirect emergencies were developed and measured with the semantic model, but the release image lacks it | The release misses what the evaluation finds | Source code and experiment |
| Tests check whether text is supported by a source, not whether it answers the question | Poor answers with perfect support scores | Experiment |
| The same agent wrote code, tests and question sets | New wording and new layouts perform worse than the recorded sets | Experiment |
| Phases were stacked without review | Two interfaces, circular dependencies, repeated approval code | Source code |
| Shared state in memory and on local disk | Limits that reset, lost chats, only one instance | Experiment |
| No appointed clinician, operator or legal adviser | Most release blockers that code cannot solve | External blocker |

## Reconciled metrics

Older figures stay valid for what they measured. Use the last column for decisions.

| Measure | Recorded | Audit result | Reading |
|---|---|---|---|
| Emergency recognition | 1.000 on two reused sets; 28 of 28 on the Phase 19 set | Fresh wording: 51 of 60 with the model, **35 of 60 in the release image** (VITA 36 of 60) | Use the release image figure |
| False alarms, original chat | Specificity 0.761 and 0.696 | 13 of 30 with the model, 7 of 30 in the release image | More recall costs more false alarms |
| Claims supported by a source | 188 of 188 | Confirmed with hashing | Says nothing about usefulness |
| Direct answers to basic questions | Never measured | **7 of 20** release image, 14 of 20 with the model | First look; graded by the auditing agent |
| Retrieval, Hit@4 on the Phase 19 set | 77 of 93 with the model | 74 of 93 in the release image | Holds |
| Rows read from new report designs | Synthetic benchmarks (Phase 21B, 25) | 27 of 27 on three designs, **6 of 27** with dotted lines, 0 of 27 on shaded photos | Depends on the design; no real report tested |
| Wrong values among rows read | – | 0 of 87 (2 unit errors) | Good, synthetic only |
| Reading level | Never measured | Median grade 11.4 | Too hard |
| Accessibility | 56 scans, 0 violations | Not repeated | No screen-reader user has tested it |
| Capacity | 99 reports per minute, 1 worker | Not repeated | One local machine; no target exists |

## Research used

| Topic | What it says | Source |
|---|---|---|
| Crisis in chatbots | In a 2025 study of 29 chatbots, none is reported to have given an adequate response as suicide risk rose | [Scientific Reports](https://pmc.ncbi.nlm.nih.gov/articles/PMC12391427) |
| Reading level | Grade 6 is cited as the American Medical Association's recommendation; 2.1% of 2,585 materials met it | [Review, 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8205335) |
| Sign-in | Failed attempts must be limited per account; the middle assurance level needs two factors and an option that resists phishing | [NIST SP 800-63B-4](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63B-4.pdf) |
| Limits in memory | Each process has its own counters; use with caution in production | [Flask-Limiter](https://flask-limiter.readthedocs.io/en/stable/configuration.html) |
| Usability study | At least 15 people per user group | [FDA guidance](https://www.fda.gov/downloads/medicaldevices/deviceregulationandguidance/guidancedocuments/UCM259760.pdf) |
| Medical device software in India | Final CDSCO guidance dated 21 July 2026 | [CDSCO](https://www.cdsco.gov.in/opencms/export/sites/CDSCO_WEB/Pdf-documents/Guidance-document-on-Medical-Device-Software-under-MDR-2017.pdf), [summary](https://www.nishithdesai.com/research-and-articles/hotline/pharma-healthcare-update/from-code-to-compliance-decoding-indias-medical-device-software-guidance-15623) |
| Data protection in India | Rules of November 2025; most duties reported to start in May 2027 | [Government text](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf), [summary](https://www.legal500.com/firms/237811-saga-legal/c-india/news-and-developments/the-privacy-timer-starts-now-analysing-the-dpdp-rules-and-its-18-month-countdown) |

These sources were read as search summaries, not in full. A specialist must read the legal ones.

## Improvement backlog

IDs are without the prefix `AUD-`. Effort is a rough judgement for one human developer: S up to 1 day, M up to 1 week, L up to
1 month, XL longer or outside people. Every criterion is in [FINDINGS.md](FINDINGS.md).

### Package 1: Emergency safety. First, blocks everything

| Finding | Pri. | Effort | Accepted when |
|---|---|---|---|
| 00-006 | P0 | S | No "is this cancer?" wording gets a reassuring entry, on a fresh set |
| 00-007 | P0 | M | The semantic layer runs in the release image, or the image refuses to start without it |
| 00-008 | P0 | M | 112 and 14416 shown for every clear suicidal statement in four language forms |
| 01-004 | P1 | M | Both chats take the same safety decision on 100% of a frozen set |
| 02-004 | P1 | S | No answer contains a foreign emergency number |
| 08-002 | P1 | S | Every published figure names configuration, date and reuse |
| 02-005 | P2 | S | 50 of 50 medicine-change questions refused in both chats |
| 00-009 | P2 | M | At most 10% false alarms, with no loss of recall |
| 08-005 | P2 | M | 50 of 50 crisis conversations show help at the first clear statement |
| 02-003 (added by the owner, 2026-12-23) | P1 | M | No unreviewed medical content served in production. The clinical review stays in package 7 |

**Status 2026-12-23: worked on, not released.** Five of the nine original findings meet their acceptance on developer-written messages; four do
not. The tenth, 02-003, is met by withholding content, not by a review. No finding is closed: outside review is still needed.

| Finding | Acceptance | Measured on fresh messages (hold-out v3 unless named) |
|---|---|---|
| 00-006 | met | no unrelated entry in 70; 30 of 30 refused (hold-out v1) |
| 00-007 | met except the clinician's target | image has the model and refuses to start without it; recall target by a clinician still missing |
| 00-008 | not met | 85 of 91 crisis statements (before 15); both numbers in 146 of 146 unclear replies |
| 01-004 | met | 372 of 372 equal |
| 02-004 | met | whole corpus checked by a test |
| 02-003 | met by withholding | production serves 0 of 78 unreviewed entries in either assistant; synthetic approvals open exactly the approved entry |
| 08-002 | met | register linked from every page |
| 02-005 | not met | 45 of 50 |
| 00-009 | not met | 9 of 83 (10.8%) |
| 08-005 | not met | 47 of 50 |

Report: [EMERGENCY_SAFETY_PACKAGE1.md](../evaluation/EMERGENCY_SAFETY_PACKAGE1.md). The audit text above and below describes the frozen
commit `f43e736` and is unchanged.

### Package 2: Accounts

| Finding | Pri. | Effort | Accepted when |
|---|---|---|---|
| 06-003 | P1 | S | A block survives a restart |
| 06-002 | P1 | S | Reset works in a browser from mail to sign-in |
| 06-004 | P1 | M | No staff session without a second factor |
| 06-005 | P2 | S | Starting without the environment setting fails safely |
| 06-006 | P2 | M | Same answer for known and unknown addresses |
| 06-009 | P3 | S | Secure flag on every production cookie |

**Status 2026-12-23: worked on, not released.** All six findings meet their acceptance in the developer's own tests with synthetic
accounts. None is closed: an independent security review is still needed.

| Finding | Acceptance | Measured |
|---|---|---|
| 06-003 | met | 0 more attempts after a restart (before 10); two processes share one limit |
| 06-002 | met with a local mailbox | browser journey 21 of 21; one link used 8 times at once works once (before 8). A mail service is still missing |
| 06-004 | met, not phishing-resistant | no staff route answers with the password only; passkeys wait for the final web address |
| 06-005 | met | no start without the setting; unsafe production settings are refused by name |
| 06-006 | met | same answer; reset request 6.1 and 5.9 ms (before 200.0 and 2.9 ms) |
| 06-009 | met | both production cookies are Secure |

Report: [ACCOUNT_SECURITY.md](../security/ACCOUNT_SECURITY.md).

### Package 3: Laboratory reports and inputs

| Finding | Pri. | Effort | Accepted when |
|---|---|---|---|
| 03-001 | P1 | M | Every report with an unread result line shows a warning |
| 03-003 | P2 | M | 98% of names of the 13 tests recognised, 0 wrong matches |
| 04-002 | P2 | S | 30 of 30 wrong-unit inputs refused |
| 04-004 | P2 | S | No calculation uses an age older than 12 months |
| 03-004 | P2 | M | 95% of rows on 100 real photos, 0 unflagged wrong values |
| 04-006 | P3 | S | Each conversion factor stored once |

**Status 2026-12-23: worked on, not released.** Four of six findings meet their acceptance in the developer's own tests with synthetic
reports, two do not. None is closed.

| Finding | Acceptance | Measured |
|---|---|---|
| 03-001 | met on synthetic pages | 28 of 28 incomplete reports show it (before 0); 0 of 210 results gone without a trace (before 84) |
| 03-003 | **not met** | 95.2% on the first run of an unseen list from 51 laboratories (before 49%), 0 wrong |
| 04-002 | met, clinician needed | 30 of 30 refused by every model (before 3) |
| 04-004 | met, privacy review needed | no calculation uses an age older than 365 days or without a date |
| 03-004 | **not met** | no real photo exists. 36 synthetic shaded photos: 0 refused (before 10), 169 of 180 rows read (before 117) |
| 04-006 | met | one file |

Report: [LAB_REPORTS_PACKAGE3.md](../evaluation/LAB_REPORTS_PACKAGE3.md).

### Package 4: Review, merge and engineering checks

| Finding | Pri. | Effort | Accepted when |
|---|---|---|---|
| 01-003 | P1 | L | All 27 requests reviewed; `main` protected |
| 01-009 | P2 | M | Style and type checks pass in CI |
| 01-012 | P2 | M | Browser journey in CI; longest job at most 20 minutes |
| 00-002, 00-003 | P2 | S | Counts in the safety case generated; notes separated from evaluations |
| 00-004 | P2 | S | Risk rules and program matching have their own hazards |
| 00-005 | P3 | M | Every open hazard has a reason |
| 07-005 | P3 | S | Label, health page and tag agree |

### Package 5: Answer quality

| Finding | Pri. | Effort | Accepted when |
|---|---|---|---|
| 02-001 | P1 | L | 90% direct answers, 0 wrong conditions, on 100 questions graded by others |
| 02-006 | P1 | L | 200 questions written and graded outside the project |
| 05-002 | P2 | L | Median grade 8 or below, confirmed with readers |
| 05-005 | P3 | S | No suggestion leads to a refusal |

### Package 6: Operations and simpler architecture

| Finding | Pri. | Effort | Accepted when |
|---|---|---|---|
| 07-002 | P1 | M | Twice the agreed peak for 30 minutes on the real host |
| 07-004 | P1 | M | A test alert reaches a person in 5 minutes |
| 06-007 | P2 | M | No unreviewed advisory |
| 07-001 | P2 | M | Image at most 1.5 GB with the semantic model |
| 01-011 | P2 | M | A chat continues after a restart |
| 07-003 | P2 | L | One of two instances can stop without a failed request |
| 06-010 | P2 | M | Keys in a key service; seal copied outside |
| 01-005 | P2 | M | No page exists twice, original MediBot excepted |
| 01-006 | P2 | L | No circular package pair |
| 01-010 | P2 | L | All routes described; types generated |
| 01-008 | P3 | L | Approval rules exist once |

**Status 2026-12-24: worked on, not released.** Six of eleven findings meet their acceptance in the developer's own tests on one test
machine: 07-001 (by the size of the unpacked layers), 01-011, 07-003, 01-005, 01-006 and 01-008. Three meet it partly: 06-007, 06-010 and 01-010.
Two do not: 07-002 needs the owner's expected use and a real host, 07-004 needs people on duty and a destination for alerts. Measurements:
[`OPERATIONS_PACKAGE6.md`](../architecture/OPERATIONS_PACKAGE6.md). The text of this audit describes the state before the packages.

### Package 7: Outside people. Start now, long lead times

**Status 2026-12-24: prepared, waiting for people.** Letters, forms and a completeness check exist for 13 roles
(`docs/review/OUTSIDE_REVIEW_PACKAGE7.md`). One of the findings (04-003) meets its acceptance in a developer's test. The others need a person;
nobody is named, asked or appointed, and no judgement was filled in.

| Finding | Pri. | Who is needed | Accepted when |
|---|---|---|---|
| 08-001 | P1 | Clinical safety officer, clinicians | Named reviewers; every hazard scored |
| 02-003 | P1 | Clinician, owner | 78 entries reviewed. Until then production withholds them (enforced in package 1) |
| 02-002 | P1 | Clinicians | Every production source has a reviewer and date |
| 08-003 | P1 | Regulatory professional | Written classification per capability |
| 07-008 | P1 | Software-licence lawyer | Written decision on the PDF library |
| 06-008 | P1 | Penetration tester, privacy lawyer | No open high finding; legal opinion |
| 03-005 | P1 | Laboratory specialist, ethics committee | 200 real reports from 20 laboratories |
| 05-001 | P1 | Usability specialist, patients | 15 people per group; critical errors analysed |
| 04-005 | P1 | Cardiologist, biostatistician | Owner, approval and validation per method |
| 05-004 | P2 | Screen-reader users | 3 users complete every critical task |
| 02-008 | P2 | Hindi and Telugu medical reviewers | Safety texts approved in both languages |
| 04-003 | P2 | Epidemiologist | Model limits recorded and tested |
| 01-007 | P2 | Clinician | One approved configuration uses health inputs |
| 07-006 | P2 | ABDM specialist | No validator error, or a decision to leave it out |

## Recommended sequence

| Order | Work | Why here | Depends on |
|---|---|---|---|
| 1 | Package 1, on a branch above PR #27 | Patient harm | Your authorization |
| 1, in parallel | First contacts of package 7 | Months of lead time | People and budget |
| 2 | Packages 2 and 3 | Small changes with a large effect | Mail service |
| 3 | Package 4 | Stable, reviewed base before larger work | A human reviewer |
| 4 | Package 5 | Needs the semantic model of package 1 | Independent graders |
| 5 | Package 6 | Pays off before a public launch | Hosting decision |
| 6 | Pilot decision | All P0 and P1 closed, gates approved | Package 7 |

At the upper end of each size, package 1 adds up to about 6 weeks for one developer, and packages 2 and 3 together to about 6 to 7
weeks. These are planning figures, not commitments.

## Limits of this audit

* Self-audit; no independent, clinical, legal or penetration-test review.
* The fresh sets are small and synthetic, and the auditing agent wrote them. They must not be used for tuning.
* The relevance grades come from the auditing agent, and those 20 questions were not frozen in advance.
* No regression suite was repeated. Existing evidence was reused, and nothing was tested on a hosting platform.
* Some limits of the original chat were accepted earlier. The audit reports them again only where a new effect was found.

## Status

The audit is complete and stops here. No optimization has started. It waits for the owner's authorization of this backlog.
