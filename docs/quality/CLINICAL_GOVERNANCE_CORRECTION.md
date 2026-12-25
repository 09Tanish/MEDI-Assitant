# Clinical governance and release enforcement: correction package

2026-12-25, on top of [pull request 38](https://github.com/09Tanish/MEDI-Assitant/pull/38) (`2214463`). Owner's decision:
`governance/governance_correction_authorization_2026-12-25.json`. Change record: `CHG-2026-046`.

> **What this is:** the software now refuses what earlier only the documents forbade. **What it is not:** a clinical approval, a validation, a security certificate or permission for a pilot.
> There are 0 clinical approvals, 0 verified reviewers, 0 of 11 release gates open and 0 participants. All people and approvals in the tests are invented.
> **RB-1 (crisis recognition) is untouched and stays open.**

## 1. Result

| Blocker | Before | Now | Who closes it |
|---|---|---|---|
| RB-1 Crisis recognition | Open | **Open, unchanged** ([figures](../evaluation/EMERGENCY_FIGURES.md)) | Independent test P-11 and the clinical safety officer |
| RB-2 One person can approve | Possible | **Refused by the server and again at every use** | Clinical safety officer signs after an independent check |
| RB-3 Three functions without a lock | They worked in production | **Refused in production until their gates pass** | The same |

RB-2 and RB-3 are "corrected in code, waiting for an independent check". The developer cannot close them (safety plan, section 1).

## 2. Two independent reviewers (CG-01)

One module decides (`preventvital/assurance/dual_review.py`); the review portal and its records are reused. It covers documents, single statements, laboratory rules, score settings,
risk rules, heart models, programs and their order. Production asks it twice: when somebody marks a content as approved, and **every time the content is used**.

### Enforcement matrix

| Requirement | How the server enforces it | Refusal code | Test (`tests/assurance/test_dual_review.py`) |
|---|---|---|---|
| Two different reviewers | Two counted places for one review, unique in the database | `dual_approval_incomplete`, `already_reviewed` | two needed and enough; same reviewer counts once |
| Verified identity | Full name, council and register number; one registration for one account | `identity_already_registered`, `duplicate_reviewer` | one person with two accounts, three spellings |
| Qualification | Checked by an administrator who is somebody else; for named subjects; ends within a year | `credential_required`, `self_verification_forbidden` | missing, revoked, expired, without end, other subject |
| Conflict of interest | Declaration for every decision; a conflict is kept but never counted | `coi_declaration_required` | needed; conflict not counted |
| Independent submissions | The second reviewer does not see the first opinion; reviewers who checked each other are refused | `reviewers_not_independent` | hidden opinion |
| Disagreement | A third qualified person settles it and must give the reason | `dual_approval_disputed` | approve, reject, change |
| Exact content | The server reads the stored content and keeps version and SHA-256; the reviewer must name the digest shown | `content_changed` | reviewed something else |
| Change ends the approval | Digest compared at every use | `dual_approval_content_changed` | title or passage changed |
| Expiry, revocation | Oldest decision at most 365 days old [CLINICAL: limit to be confirmed]; one administrator or qualified clinician can withdraw; a withdrawn qualification ends its approvals; an older approval never returns | `dual_approval_expired`, `dual_approval_revoked`, `reviewer_qualification_revoked` | each |
| History | Every step with person and time; decisions and events cannot be changed or deleted through the application | – | change and deletion refused |
| No self-approval | Author, importer and submitter are refused | `self_review_forbidden` | author, submitter |
| No administrator's way round | An administrator is no reviewer; no switch, field or command skips a step | `credential_required` | direct API calls |
| Same moment | Row lock and unique places | `concurrent_change` | four threads at once, SQLite and PostgreSQL |
| **Old approvals** | They have no link to content, no place and no qualification, so **they never count** | `dual_approval_missing` | also when somebody links them afterwards |

A finished review is not a release. The gates of the function are still needed.

## 3. Locks of the functions (CG-02)

One lock stands before every address of the API (`preventvital/assurance/access.py`). All 243 are in exactly one class; a test fails when a new one is not, and production refuses it.
The checks inside the engines, the report worker and the text policy stay, so a request must pass both.

| Function | Capability | Locked | Still open to the person |
|---|---|---|---|
| Reading of reports | `lab_report_extraction` (**new lock**) | Upload, reading again, adding lines, confirming; also the worker and the engine | Existing reports, original file, corrections, deletion |
| Medical interpretation | `lab_interpretation_rules` | Interpretation, cards, trends, summary, comparison | Own values as confirmed; the PDF for the doctor without comparison or questions |
| Health tracking, analytics | `health_tracking` (**new lock**) | New readings, import, history, goals, care notes, calculations, trends | See, correct, delete existing entries |
| Vital Score | `vital_score` | All | – |
| Risk rules | `health_risk_rules` | All | – |
| Preventive care | `preventive_program_matching` | Catalogue, suggestions, joining, activity | Existing participation: see, change, delete |
| Heart | `cardiovascular_model_estimate` | Assessment, readiness | – |
| VITA | `knowledge_rag_answers`, `vita_personalization` | Every medical text, text by text | Emergency help, refusals, greetings |
| MediBot | `medibot_general_chat` | Every medical text, text by text | The same |
| Saved conversations | `vita_conversation_memory` (**new lock, both assistants**) | New saving | Read, rename, export, delete what is saved |
| Illustrations | policy `off` | Always off in production, whatever the setting says | – |

**Never locked:** emergency recognition, 112 and Tele-MANAS; sign-in and account security; consent; own records; export; deletion; incident reports.
An emergency typed into a closed function is answered with the emergency help. If the release records cannot be read, functions stay closed and emergency help stays open.

**New: export of everything** (`POST /api/v1/me/export`, with password). All own records in one file. Computed results are named without their text, because that is unapproved interpretation.
Whether this is enough for the right of access needs a lawyer [LEGAL]. There is no button for it yet.

## 4. Pilot controls (CG-03)

**Off. A pilot with real people cannot be switched on:** the setting knows only `off` and `synthetic`, and production accepts only `off`.

| Control | How | Checked |
|---|---|---|
| Invitation only | Code for one address, one use, 14 days, can be withdrawn; only digests stored; in synthetic mode only reserved test addresses | Wrong, foreign, used, withdrawn, expired code; four uses at once |
| Eligibility | Age 18 to 75 and nine questions from the protocol; staff confirms the clinical questions, which the software never asks | Every criterion alone; nothing about the answers is stored |
| Consent | Exact version, never preselected | Missing, wrong, old |
| Capabilities | Default none; unknown or prohibited ones stop the start | A pilot never opens a gate |
| Emergency stop | One administrator or clinician stops everything at once; **another** administrator starts it again; also a server setting | Effect on the next request; emergency help and own records stay |
| Withdrawal | At once, without a reason, also when the pilot is off or the service stopped; data stays until the person deletes it | No quiet way back |
| Log | Invitation, joining, refusal, leaving, exclusion, stop and start | Codes only, no health information |

## 5. What is still open

* RB-1, all 28 weaknesses, 83 hazards, 7 candidate hazards and every unmet target: **unchanged**.
* SG-9 (study fields in incident reports) and SG-11 (signal to a doctor on duty): not built.
* A person decides whether a qualification is genuine; the software cannot ask a medical council. An administrator with several convincing false identities, or somebody with direct access to the database, is not stopped.
* The gates themselves are still decided by one accountable person each. The owner asked for two reviewers for content.
* The registration page has no field for an invitation code, and there are no pages for reviews of content, pilot or stop. All work through the API only; interface work is not authorized.
* The lock of production does not apply during development, except for the emergency stop and the pilot rules. Such a server answers only on its own computer.
* This check was made by the developer. **It is no independent security test.**

## 6. Evidence

Developer's checks, invented data only.

| Check | Result |
|---|---|
| Full regression, SQLite and PostgreSQL 16 | 3,111 passed, 0 failed, 4 skipped (three need OCR engines used for comparisons only, one needs the original language model and runs in CI) |
| Two reviewers: every line of section 2, four requests at once on both databases | 31 of 31 |
| Direct API calls, stop, damaged records, development and production settings, unlisted routes | 20 of 20 |
| Pilot controls | 41 of 41 |
| Export of all data | 4 of 4 |
| Migration `0023`: upgrade, downgrade, upgrade again; old single and double approvals survive unchanged and count for nothing | 8 of 8, both databases |
| Browser, **production** server: closed function refused and explained, nothing stored, 13 pages open, emergency help | 36 of 36 |
| Browser, development server: complete patient journey; charts, contrast, emergency view | 65 of 65; 317 of 317 |
| Backup and restore rehearsal with reports | Passed |
| Change control, traceability, dependency circles, API description, lint, types | Passed |

**Changed in CI:** the container test uploaded a report in production, which is now refused. Production has to prove the refusal; the same image also runs as a development server, where all earlier journeys still run in full.
Tests that relied on the open functions now approve invented content with two invented reviewers. No expected safety result was relaxed. CI results: pull request [#39](https://github.com/09Tanish/MEDI-Assitant/pull/39).
One CI run of the Windows demonstration failed once without a known cause ([known limitations](KNOWN_LIMITATIONS.md), 170).

## 7. Handover for Phase 16

Phase 16 is **not authorized** and has not begun.

| Needed before | State |
|---|---|
| Independent test of crisis recognition (RB-1, P-11) | Not begun |
| Clinical safety officer; signature for RB-2 and RB-3 | Nobody named |
| Real reviewers: at least two for each subject, a third for disagreements, an administrator who checks registers | 0 |
| Decisions on 78 MediBot entries and every document under the new rule | 0 |
| Independent security test, including this package | Not begun |
| 12 prerequisites of the pilot | 0 met |
| Review and merge of the open pull requests | 0 merged |

**On the first server with this version:** back up; run migration `0023`; expect reading of reports, tracking and saving of chats to be closed; verify reviewers again (old entries lack number, end or subject and do not count);
try the emergency stop with two administrators.
