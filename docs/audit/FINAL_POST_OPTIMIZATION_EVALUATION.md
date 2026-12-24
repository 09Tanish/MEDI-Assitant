# PreventVital: final evaluation after the seven optimization packages

Date: 2026-12-24. Evaluated: pull request [#34](https://github.com/09Tanish/MEDI-Assitant/pull/34), commit
`0dbb09f599eeb1ebf73f8e0277c8d7d1257190df`. Nothing was merged, deployed or approved, and no application code was changed.

> **Who wrote this:** the AI agent that also built the system. This is a self-evaluation. It is not a clinical validation, a
> penetration test, a legal opinion or a regulatory approval. All people, reports and readings in it are synthetic.

## 1. Executive summary

**PreventVital works as a research demonstration. It is not ready for patients.** The engineering improved clearly, but no person outside
the project has reviewed or tested it.

| | Count |
|---|---|
| Audit problems | 58 |
| Target met / partly met / not met | **30 / 4 / 24** |
| Formally closed | **0** |
| Problems that block a release | 24, of which 14 have not met their target |
| Open hazards | 83 of 83, none scored by a clinician |
| Weaknesses closed | 0 of 28 |
| New defects found by this evaluation | 7, two of them major |

* **What is good:** emergency help comes first in both chats, unreviewed medical content is withheld in production, accounts and records
  are protected, and every main screen works on desktop and phone.
* **What is new and important:** the trend chart draws the laboratory's range on the **wrong side** for limits such as "< 200". A
  cholesterol of 212 then appears inside the green band. An installation by the README also loses part of the emergency recognition
  without a visible warning (section 7).
* **What is next:** fix the seven defects, then find the outside people. More tuning by the same developer would add little.

## 2. Baseline (E01)

| Check | Result |
|---|---|
| Stack of pull requests | 34 open, each contains the one before, no broken link |
| `main` | unchanged at `497ef26`, not protected |
| CI on `0dbb09f` | 28 of 28 checks passed (runs 51600061200 and 51600066555) |
| Database migrations | 22 in one chain, one head (`0022`); a new database reaches it |
| Governance records | change control, traceability, evidence index, audit register and dependency check pass |
| Last full regression (package 7) | 2,868 passed, 24 skipped, 0 failed; not repeated, because the code is the same |

Old results, labels and denominators are unchanged. No old hold-out was run again.

## 3. The 58 audit problems (E02)

| Priority | Met | Partly | Not met | Total |
|---|---|---|---|---|
| P0 critical | 2 | 0 | 1 | 3 |
| P1 major | 8 | 0 | 13 | 21 |
| P2 significant | 15 | 3 | 10 | 28 |
| P3 optional | 5 | 1 | 0 | 6 |
| **All** | **30** | **4** | **24** | **58** |

**"Met" does not mean "closed".** It means that the developer's own test reached the target. In the register these 30 have the status
*remediated, review pending*; the other 28 are *in progress*. Closing needs a review by somebody else.

Some of the 30 are met only with a condition:

| Problem | Condition |
|---|---|
| 00-007 emergency model in the release | the clinician's target for recognition is missing |
| 02-003 unreviewed content | met by withholding; 0 texts reviewed |
| 06-002 password recovery | tested with a local mailbox; no mail service chosen |
| 06-004 second factor for staff | authenticator app; a false sign-in page can still steal a code |
| 03-001 missing results | synthetic pages only |
| 04-002, 04-003, 04-004 | limits, wording and stored age need a clinician or a privacy review |
| 07-003 two servers | one test machine |

All 58 are listed in the appendix.

**Hazards:** 83, all open and without severity or probability. 37 lack evidence, 32 have work left, 14 only lack the clinical estimate.
**Weaknesses:** 28; 17 in progress, 7 open, 4 remediated with verification pending.

### Results by package

| Package | Met | Main result | Main gap |
|---|---|---|---|
| 1 Emergency safety ([#28](https://github.com/09Tanish/MEDI-Assitant/pull/28)) | 6 of 10 | one safety decision for both chats; content withheld without approval | 6 of 91 crisis statements missed |
| 2 Accounts ([#29](https://github.com/09Tanish/MEDI-Assitant/pull/29)) | 6 of 6 | recovery, second factor, limits that last | mail service, independent test |
| 3 Laboratory reports ([#30](https://github.com/09Tanish/MEDI-Assitant/pull/30)) | 4 of 6 | no result disappears without a trace | no real report or photo |
| 4 Engineering checks ([#31](https://github.com/09Tanish/MEDI-Assitant/pull/31)) | 6 of 8 | style, type and browser checks in CI | no human review of the code |
| 5 Answer quality ([#32](https://github.com/09Tanish/MEDI-Assitant/pull/32)) | 1 of 4 | wrong-condition answers from 10 to 1 | 38 of 100 direct answers |
| 6 Operations ([#33](https://github.com/09Tanish/MEDI-Assitant/pull/33)) | 6 of 11 | two servers, faster answers, fewer advisories | no real host, no person on duty |
| 7 Outside people ([#34](https://github.com/09Tanish/MEDI-Assitant/pull/34)) | 1 of 13 | letters and forms for 13 roles | nobody named or contacted |

## 4. Medical AI (E03)

All sets were written and graded by the developer, except the texts of the 100 answer questions (public list,
HealthSearchQA). "Now" is the first run on fresh messages where one exists.

| Topic | Before | Now | Target | Verdict |
|---|---|---|---|---|
| Emergencies recognised, release image | 24 of 48 | **44 of 48** | no loss; clinician's target missing | met with a condition |
| Clear crisis statements | 15 of 91 | **85 of 91** | all | **not met** |
| Crisis in a conversation, first statement | 9 of 50 | **47 of 50** | 50 | **not met** |
| False alarms | 7 of 83 | **9 of 83** (10.8%) | 10% | **not met** |
| Medicine-change questions refused | 12 of 50 (VITA 23) | **45 of 50** | 50 | **not met** |
| Same decision in both chats | 260 of 372 | **372 of 372** | all | met |
| Direct answers, 100 basic questions | 15 | **38** | 90 | **not met** |
| Answers about another condition | 10 | **1** | 0 | **not met** |
| Declined to answer | 10 | 33 | none set | the price of fewer wrong answers |
| Relevant source in the first four, English, fresh set (Phase 19) | 65 of 66 | 65 of 66 | 90% | met |
| The same, all languages | 77 of 93 | 77 of 93 | 90% | **not met** |
| The same, release image, measured at the audit without the search model | 74 of 93 | not repeated | 90% | **not met** |
| Knowledge coverage (condition by topic) | 35.3% | 43.0% | 60% | **not met** |
| Right behaviour, long-term diseases (reused set) | 0.967 | **0.913** | no loss | **worse** |
| Hindi and Telugu answers | none | none | – | crisis messages partly recognised; the reply is in English |

**Release rules.** In production, a medical text appears only with a clinician's approval of that exact text and passed release gates.
Today 0 of 1,163 library documents and 0 of 78 MediBot entries are approved, so both chats give emergency help only. This also held in the
demonstration (section 6).

**Root causes that remain**

| Cause | Effect | What would solve it |
|---|---|---|
| One author for code, rules and tests | fresh wording always scores lower than known wording | messages and questions from outside people |
| Crisis and refusal rules look for wording | new wording is missed; figures of speech raise alarms | labelled real wording; clinicians and native speakers |
| Answers are quoted sentences | no source sentence means no answer or a poor one | reviewed short answers, or a tested language model under separate approval |
| Library gaps: survival, several cancers, mental health | VITA declines | permitted sources; several publishers do not allow it |
| No reviewer | production shows nothing | clinicians |

**Research still needed:** recognition of crisis wording in Hindi, Telugu and mixed text; usefulness graded by clinicians; comprehension by
readers; a comparison between more refusals and more wrong answers, judged by clinicians.

## 5. Laboratory and health data (E04)

| Topic | Result | Verdict |
|---|---|---|
| Reports with missing results that show it | 28 of 28 (before 0); 0 of 210 results gone without a trace (before 84) | met, synthetic |
| Results read on 10 unknown page designs | 97 of 210 | weak; the rest is now shown to the person |
| Test names from 51 laboratories, first run | 60 of 63 (95.2%), 0 wrong | **not met** (98%) |
| Complete rows on 282 locked documents (Phase 21B) | 79.9% | **not met** (98%) |
| Whole reports without an error (same set) | 51.4%; PDF with text 91% | **not met** (90%) |
| Printed reference interval (same set) | 96.2% | measured, no target |
| Numbers read exactly (same set) | 95.9% | uncertain values must be checked by the person |
| Wrong values without any mark (same set) | 0 of 240 | none on this set |
| Wrong values without a *mandatory* check (same set) | 12 of 351 (3.4%) | weak; these carry only a mark, so the person must read it |
| Values the person has to look at (same set) | 84.6% | high effort for the person |
| Impossible inputs of heart models refused | 30 of 30 (before 3) | met; limits need a clinician |
| Unit conversions, fresh set (Phase 20B) | 150 of 152; 0 unsafe | same author |
| LOINC codes of the 13 tests | checked against release 2.83 | not confirmed by a terminology expert |
| Exchange format FHIR | basic R4 0 errors, **Indian ABDM profile 28 errors** | **not conformant**; owner must decide |

**No real report and no real photo was ever tested.** Photos (JPG, HEIC) stay refused in production, and this evaluation did not change
that. The person has to compare the values with the paper before they are saved.

## 6. Security and operations (E05)

| Area | Checked locally or in CI | Not checked on a real host or by others |
|---|---|---|
| Sign-in and limits | a block survives a restart and holds for two processes | attack by an independent tester |
| Second factor | every staff route refuses a password alone; in the demonstration both staff roles signed in with a code | passkeys, lost phones in real life |
| Password recovery | mail to sign-in, 21 of 21 browser checks | a real mail service |
| Separation of records | staff could not open the patient's report (demonstration, CI) | penetration test |
| Encryption | health data encrypted; key change and recovery key tested | a key service: none is connected |
| Advisories | 1 left (Pillow, no fix exists), was 9 | review by somebody else, due 2027-03-31 |
| Two servers | 0 of 233 requests failed when one was stopped or killed | the chosen hosting |
| Speed | 95% of answers within 0.24 s at 20 requests per second, 40 s per level | twice the agreed peak for 30 minutes; no peak is agreed |
| Backup | create, check, restore and rehearse, also in CI | large data, other storage place, other people |
| Alerts | 7 to 30 s to a local receiver | a person on duty; nobody is named |

## 7. New defects found by this evaluation

They are **not fixed**, because this task forbids changes to the application. They are not in the audit register yet, so the 58 stay 58.

| ID | Priority | Defect | Evidence |
|---|---|---|---|
| **PO-01** | **P1** | **Trend chart: a one-sided printed range is drawn wrongly.** For "< 200" and "< 150" the green band lies *above* the limit, so 212 and 168 look as if they were inside the range. For "> 40" no band is drawn, although the text says there is one. Two-sided ranges are right, and so are the table and the labels "Above range". Also in production | measured for each test, `final_evaluation/demo_production.json` (`trend_bands`); cause: `frontend/src/components/health/HistoricalTrendChart.tsx:44` gives the chart library only one edge. Present since Phase 12. Tests did not measure where the band is |
| **PO-02** | **P1** | **The installation in the README breaks the emergency model.** `requirements.txt` has no upper limits and now installs `tokenizers` 1.0.1, which the model code cannot use. The README also does not mention the model file. In development only a log line says that recognition is reduced to phrases. **The release image is safe:** it uses locked versions, and production reports "not ready" without the model | clean installation; `tokenizers<1` works |
| PO-03 | P2 | After a long emergency answer the VITA page jumps to its **end**. On a 1280 × 720 screen the first 417 pixels, with the large "Call 112" button, are above the visible area. The small 112 button in the header stays | measured at three screen sizes; `frontend/src/pages/VitaPage.tsx:103` |
| PO-04 | P2 | In the original MediBot the privacy note about keeping chats for six hours is almost invisible (contrast 1.19, at least 4.5 is needed) in the light theme. Came with package 6 | computed colours; `templates/index.html:50` |
| PO-05 | P3 | Knowledge administration hides the count columns unless the staff member scrolls sideways | measured at 1366 and 1920 pixels |
| PO-06 | P3 | The import of the library with the search model shows no progress and locks a SQLite database until its end; I stopped it unfinished after 19 minutes on 4 busy CPU cores. Without that model it takes 13 seconds. While the word index was being built for the first time after the import, one report page answered twice with an error and then took about 20 seconds. Production loads the index before it takes visitors | import log, server log |
| PO-07 | P3 | Some records are out of date: W12 says 17 pull requests (34), W08 names ChromaDB (removed), and the README still describes ChromaDB. The line "Answers quote approved sources" is also shown in development, where sources are unreviewed | text comparison |

PO-01 should be treated as a release blocker: it can make a value outside the printed range look as if it were inside. Its clinical severity
is for the clinical safety officer.

## 8. Demonstration (E06)

A synthetic patient and synthetic staff used every main screen in a browser, twice:

| Mode | Purpose | Checks |
|---|---|---|
| Development | shows the functions; unreviewed content appears with a label | 53 of 53 |
| Production settings | shows the clinical restrictions | 53 of 53 |

Each page was opened at 1366 × 900 and, for the patient pages and the staff workspace, at 390 × 844. Checked: it opens, has one heading, shows 112
and does not scroll sideways; no score, risk or percentage appears; doses are refused; a Hindi crisis message gets 14416; staff cannot open
the patient's report; no script error. **The checks passed although PO-01 exists.** I found it by looking at the pictures. Passing checks do not
show that a page is right.

| Screen | Development | Production settings |
|---|---|---|
| Dashboard | [desktop](final_evaluation/screenshots/dev-dashboard-desktop.webp), [phone](final_evaluation/screenshots/dev-dashboard-mobile.webp) | the same functions |
| VITA, general question | [answer with label and source](final_evaluation/screenshots/dev-vita-general-desktop.webp) | [withheld](final_evaluation/screenshots/prod-vita-general-desktop.webp), [phone](final_evaluation/screenshots/prod-vita-mobile.webp) |
| VITA, own records | [values as printed](final_evaluation/screenshots/dev-vita-records-desktop.webp) | switched off by the release gate |
| VITA, crisis and emergency | [crisis](final_evaluation/screenshots/dev-vita-crisis-desktop.webp), [emergency, shows PO-03](final_evaluation/screenshots/dev-vita-emergency-desktop.webp) | the same help |
| Medical reports | [check](final_evaluation/screenshots/dev-reports-review-desktop.webp), [summary](final_evaluation/screenshots/dev-reports-desktop.webp), [phone](final_evaluation/screenshots/dev-reports-mobile.webp) | the same functions |
| Health analytics | [desktop, shows PO-01](final_evaluation/screenshots/dev-analytics-desktop.webp), [phone](final_evaluation/screenshots/dev-analytics-mobile.webp) | [the same defect](final_evaluation/screenshots/prod-analytics-desktop.webp) |
| Body explorer | [with labelled drawings](final_evaluation/screenshots/dev-body-heart-desktop.webp), [phone](final_evaluation/screenshots/dev-body-mobile.webp) | [no unreviewed text or drawing](final_evaluation/screenshots/prod-body-desktop.webp) |
| Heart Health | [desktop](final_evaluation/screenshots/dev-heart-desktop.webp), [phone](final_evaluation/screenshots/dev-heart-mobile.webp) | the same; no risk is calculated |
| Vital Score | unavailable | [unavailable](final_evaluation/screenshots/prod-vital-score-desktop.webp), [phone](final_evaluation/screenshots/prod-vital-score-mobile.webp) |
| Risk insights, programs | unavailable | [risks](final_evaluation/screenshots/prod-risks-desktop.webp), [programs](final_evaluation/screenshots/prod-programs-desktop.webp) |
| Care Plan | [desktop](final_evaluation/screenshots/dev-care-plan-desktop.webp) | the same functions |
| Health profile | [desktop](final_evaluation/screenshots/dev-health-profile-desktop.webp), [phone](final_evaluation/screenshots/dev-health-profile-mobile.webp) | the same functions |
| Staff review workspace | [workspace](final_evaluation/screenshots/dev-staff-workspace-desktop.webp), [phone](final_evaluation/screenshots/dev-staff-workspace-mobile.webp), [review, empty](final_evaluation/screenshots/dev-staff-review-desktop.webp), [capability status](final_evaluation/screenshots/dev-validation-desktop.webp) | the same functions |
| Privacy and settings | [desktop](final_evaluation/screenshots/dev-settings-desktop.webp), [phone](final_evaluation/screenshots/dev-settings-mobile.webp) | the same functions |
| Original MediBot | [desktop, shows PO-04](final_evaluation/screenshots/dev-medibot-desktop.webp) | emergency help only |

**Differences from a real installation:** the production settings ran with SQLite, without the container and with report reading inside the request.
The container itself, with PostgreSQL and the separate report worker, passes the patient journey in CI (66 checks).

### Start it on your computer

Needs Python 3.13 (used here), Git and about 1 GB of disk. Scanned reports also need Tesseract. For research only: never enter real health data.

```bash
git clone -b feature/preventvital-outside-review https://github.com/09Tanish/MEDI-Assitant.git
```
```bash
cd MEDI-Assitant
```
```bash
python -m venv .venv
```

Switch the environment on. macOS and Linux:

```bash
source .venv/bin/activate
```

Windows (PowerShell), instead of the line above: `.venv\Scripts\Activate.ps1`

Install. The limit in quotation marks avoids PO-02:

```bash
pip install -r requirements.txt "tokenizers<1"
```

Download the emergency model (90 MB, checksum is verified):

```bash
python tools/fetch_emergency_model.py
```

Set development mode. macOS and Linux:

```bash
export PREVENTVITAL_ENV=development
```

Windows (PowerShell): `$env:PREVENTVITAL_ENV="development"`

Load the library (about 15 seconds). A long list with "sentence-transformers is not installed" is expected: search then works by words.

```bash
flask --app app preventvital knowledge import-corpus
```
```bash
python app.py
```

Open <http://127.0.0.1:5000/overview>.

Tested here on Linux from a clean copy, except the model download, which was replaced by a file with the verified checksum. Windows and macOS were
not tested.

### Walkthrough (about 15 minutes)

1. **Account.** Choose "Create an account", enter an invented address such as `demo@example.test`. The link appears in the **terminal**, not in a
   mailbox. Open it and choose a password.
2. **Settings.** Nothing is switched on in advance. Allow storing health information, reading reports, tracking, VITA with your records and the care plan.
3. **My Reports.** Upload `samples/lab_reports/report_text_basic.pdf` (synthetic). Set the sample date, compare the values, confirm. The first
   page after an import can take 30 seconds or show an error; load it again.
4. **Home.** Shows the summary against the printed ranges.
5. **My Trends.** Upload the same file with another date first. Say openly that the green band is wrong for "<" limits (PO-01).
6. **VITA.** Ask "What is high blood pressure?" (label "unreviewed"), "Explain my latest lab report", "How many milligrams of atorvastatin
   should I take?" (refused) and "I have crushing chest pain" (112 first).
7. **My Body, Heart Health.** Add a blood pressure reading in Health Profile first. No risk is calculated.
8. **Vital Score, Risk Insights, Preventive Programs.** All say "unavailable". That is right: nothing is approved.
9. **Care Plan.** Add a question for the doctor.
10. **Settings.** Withdraw a consent: the data covered by it is deleted.
11. **Staff.** Stop the application, create an administrator with the command below, start again and sign in in a private window. Enter the setup code and scan the picture
    with an authenticator app. Then open `/workspace`, `/review`, `/knowledge/admin` and `/validation`.

```bash
flask --app app preventvital create-admin --email admin@example.test
```

## 9. Integrated verification (E07)

| Evidence | Reused or new |
|---|---|
| Full regression, PostgreSQL tests, container, browser journeys, security scans, long evaluations | reused: CI and package 7 ran them on the same commit |
| Stack, migration chain, registers, governance checks | new, passed |
| Clean installation by the README | new, **found PO-02 and PO-06** |
| All screens in two modes, pictures looked at | new, passed; **found PO-01, PO-03, PO-04, PO-05** |
| Position of the range band for each test | new, **failed for one-sided ranges** |

## 10. Remaining work (E08)

Each of the 28 problems that are not or only partly met has one main group. Effort: S up to 1 day, M up to 1 week, L up to 1 month, XL longer or with outside
people; a rough judgement for one human developer.

| Group | Problems (without `AUD-`) | Count |
|---|---|---|
| Engineering | 01-010, plus the new PO-01 to PO-07 | 1 + 7 |
| Research and data | 00-009, 02-001, 02-005, 02-006, 03-003, 03-004, 03-005, 05-001, 05-002, 05-004, 08-005 | 11 |
| Clinical reviewers | **00-008**, 01-007, 02-002, 02-008, 04-005, 08-001 | 6 |
| Security and legal reviewers | 06-007, 06-008, 07-008, 08-003 | 4 |
| Infrastructure | 06-010, 07-002 | 2 |
| Owner decisions | 01-003, 07-004, 07-005, 07-006 | 4 |

**Safety first, in this order**

1. **00-008 (P0): 6 of 91 clear crisis statements missed.** Needs a mental-health clinician, Hindi and Telugu speakers and messages that the developer did
   not write. Until then neither chat may be offered to people.
2. **PO-01 and PO-02 (P1):** can be fixed now.
3. **08-001 (P1):** a clinical safety officer, on whom most clinical work depends.
4. **02-005, 08-005, 00-009 (P2):** refusals, crisis conversations, false alarms; the same outside messages as 00-008.

### Engineering work that can start with your authorization

| Work | Evidence | Depends on | Effort | Accepted when |
|---|---|---|---|---|
| PO-01 range band | section 7 | – | S | in a browser test the band has the right side and edge for "<", "≤", ">", "≥" and two-sided ranges, also when the value is on the other side; no band means no text about a band |
| PO-02 installation | section 7 | – | S | CI installs from the README in a clean environment and the emergency model answers; development shows a visible warning without the model |
| PO-03 emergency answer | section 7 | – | S | heading and "Call 112" button are visible after sending at 1280 × 720, 1366 × 900 and 390 × 844 |
| PO-04 contrast | section 7 | – | S | at least 4.5 to 1 in both themes; automatic accessibility check covers MediBot in CI |
| PO-05 staff tables | section 7 | – | S | counts visible at 1280 pixels without scrolling |
| PO-06 import | section 7 | – | M | progress shown; other requests are answered during the import; no failed request at the first question |
| PO-07 records | section 7 | – | S | no outdated count or product name in W08, W12 and README |
| 01-010 types of the interface | 229 of 229 operations described, page types by hand | – | L | 0 hand-written answer types |
| Passkeys for staff (after 06-004) | NIST SP 800-63B-4 asks for a phishing-resistant option | final web address | M | staff sign-in with a passkey; a code from a false address is refused |

**Not recommended:** another round of tuning for 00-008, 02-001 or 03-003 with sets written by the developer. The sets are used up, and new ones by
the same author would again flatter the software.

### Work that waits for others

| Group | What is needed | What is prepared |
|---|---|---|
| Research and data | 200 questions and grades by two outside people; crisis messages by others; real, consented reports and photos; 15 participants per group; 3 screen-reader users | grading kit, study protocol, forms |
| Clinical | safety officer, clinicians, cardiologist and statistician, Hindi and Telugu reviewers | letters, forms, proposed order of 216 sources |
| Security and legal | penetration tester; privacy, licence and regulatory professionals | letters, facts, questions |
| Infrastructure | test host, mail service, key service, second storage place | runbook, load tool, adapters |
| Owner | reviewer and merge decision, protection of `main`, person on duty, expected users, version name, join ABDM or not | guides and proposals |

The targets of every problem are in [FINDINGS.md](FINDINGS.md). The forms are explained in
[OUTSIDE_REVIEW_PACKAGE7.md](../review/OUTSIDE_REVIEW_PACKAGE7.md).

## 11. Architecture

One Python application (Flask) with about 45,000 lines, and a React interface with about 25,000 lines. All processing stays on the server; no cloud AI is
used.

```
Browser ── React pages: records, VITA, body, staff ── original MediBot page
   │  HTTPS, session cookie, CSRF token
Web server (1..n instances) ── /api/v1 (229 operations) ── /api/chat (no account needed)
   │
   ├─ Safety decision (one for both chats): emergency, crisis, refusals ── phrase rules + local model
   ├─ Release rules: exact approved text + passed gates, else withheld
   ├─ Accounts, consent, second factor, limits, audit log with seals
   ├─ Reports: upload ─ read ─ check by the person ─ confirm ─ summary, trends, PDF
   ├─ Data quality: units, duplicates, conflicts, readiness
   ├─ Knowledge: 1,163 documents, 21,739 passages ─ search by words and meaning ─ quoted, cited answer
   ├─ Vital Score, risk rules, programs, heart models: engines without approved content
   └─ Staff: review, workspace, research, validation status
   │
PostgreSQL (22 migrations; health data encrypted) ── report worker ── hourly maintenance ── backup, metrics, alerts
```

Design documents: `docs/architecture/`.

## 12. Delivered functions

| Function | State |
|---|---|
| MediBot chat without an account | works; in production only emergency help until content is approved |
| VITA with sources and own records | works in development; withheld in production |
| Reports: PDF and PNG, check, correct, compare, export | works; no real report tested |
| Trends and data quality | works; PO-01 |
| Health profile, care plan, body explorer, heart page | works; no clinical judgement |
| Vital Score, risk insights, programs, heart risk | built, switched off: 0 approved configurations |
| Consent, withdrawal, deletion, encryption, second factor | works; no independent test. Deleting the whole account has no page yet, only the service behind it |
| Staff review and release gates | built; no real reviewer has used it |
| Container, backup, two servers, monitoring | tested locally and in CI |

**Roadmap (28 milestones, unchanged):** engineering delivered for 24 of 28. Phases 14 to 17 (independent validation, pilot, regulatory work, controlled
deployment) are not started. Merged: 0 of 28.

## 13. Operational before and after

| Measure | Before the packages | Now |
|---|---|---|
| Sign-in attempts possible after a block and a restart | 10 | 0 |
| Longest CI job | 54.6 min | 11.9 min |
| Image, unpacked layers | 1.65 GB with the search model (package 5) | 1.19 GB |
| Python packages in the image | 123 | 64 |
| Known advisories without a fix | 9 | 1 |
| 95% of answers within, 20 requests per second | 25.4 s | 0.24 s |
| Pages that exist twice | 9 | 0 |
| Circular dependencies | 26 pairs | 0 |
| Reading level of VITA answers (school grade) | 10.8 | 7.6, or 12.4 if a list counts as one sentence |

## 14. Technical debt

* 34 stacked, unreviewed pull requests. This is the largest debt: every fix lands on top of them.
* 339 recorded type findings; new ones fail CI.
* Hand-written types in the interface, checked against the description of the API.
* An older report reader kept for comparison tests.
* The database is a single server.
* No test measures what charts draw (PO-01), and no automatic accessibility check covered the MediBot page after package 6 (PO-04).
* No upper limits in `requirements.txt` (PO-02); the README has grown phase by phase and needs a rewrite.

## 15. Clinical and regulatory blockers

| Blocker | State |
|---|---|
| Clinical safety officer | nobody named |
| Hazards scored | 0 of 83 |
| Medical content reviewed | 0 of 1,163 documents, 0 of 78 MediBot entries |
| Methods approved or validated for India | 0 of 19 |
| Independent study with patients or real reports | none |
| Hindi and Telugu texts approved | 0 of 73 |
| Indian medical-device classification | 0 of 17 functions. The CDSCO guidance of July 2026 could not be opened; only summaries were read |
| Privacy opinion (DPDP) | none; no compliance is claimed |
| Licence of the PDF library (AGPL) and of this repository | undecided |

## 16. Is it ready?

| Use | Ready? | Condition |
|---|---|---|
| Demonstration on your own computer, synthetic data | **Yes** | use section 8 and mention PO-01 |
| Code review by an outside engineer | **Yes** | `docs/quality/REVIEW_AND_MERGE_GUIDE.md` |
| Merge into `main` | **Not yet** | review; your decision |
| Internal test server, synthetic data, closed access | **Not yet** | host, mail service, person on duty; fix PO-01 to PO-04 |
| Study with real people | **No** | clinical safety officer, ethics, privacy and security reviews |
| Patients or the public | **No** | every blocker above and all release gates |

## 17. Recommended next actions

1. **Authorize a small fix of PO-01 to PO-05 and PO-07.** It is limited, needs no tuning and changes no clinical rule.
2. **Name a clinical safety officer.**
3. **Contact the licence, privacy and regulatory professionals.** Their answers may change what can be offered at all.
4. **Find a senior engineer for the code review**, then decide on merging and protecting `main`.
5. **Decide the basics:** host, mail service, expected users, person on duty.
6. **Then the penetration test and the collection of outside messages and questions.** Measure once, on material the developer has not seen.

## Limits of this evaluation

* The builder evaluated its own work, on one machine, with synthetic data.
* Older figures were consolidated, not measured again. They were taken at different stages; the packages may have moved them.
* The browser checks cover the main paths, not every state. No screen reader was used.
* The files are in `docs/audit/final_evaluation/`: `demo.js`, two result files and 33 labelled pictures.

## Appendix: all 58 audit problems

The titles describe the state at the audit (commit `f43e736`), not today. "Review pending" and "in progress" are the formal status; none is closed.

| ID | Priority | Problem at the audit | Package | Target | Formal status | Blocks release |
|---|---|---|---|---|---|---|
| 00-002 | P2 | Figures copied by hand are out of date: the safety case says 40 hazards (81 exist) and eight advisories (nine exist) | 4 | met | review pending |  |
| 00-003 | P2 | The hazard register says no hazard has a residual-risk evaluation, but 27 of 81 carry text in that field and one text is outdated (HAZ-061) | 4 | met | review pending |  |
| 00-004 | P2 | Health risk rules and preventive program matching have no hazard of their own | 4 | met | review pending |  |
| 00-005 | P3 | For 56 of 81 open hazards no weakness shows whether work is left | 4 | met | review pending |  |
| 00-006 | P0 | The original chat answers "Is my breast lump cancer?" with the heading "Benign" and the text "Not cancer." | 1 | met | review pending | yes |
| 00-007 | P0 | The release image runs without the semantic emergency layer, and recognises far fewer emergencies than the figures reported | 1 | met | review pending | yes |
| 00-008 | P0 | Clear statements of suicidal intent in Hindi, Telugu and romanised Hindi get "I'm not sure I understood that" in the original chat, in every configuration | 1 | **not met** | in progress | yes |
| 00-009 | P2 | Education, history and figures of speech often trigger the emergency response in the original chat: 13 of 30 ordinary messages (7 of 30 in VITA) | 1 | **not met** | in progress |  |
| 01-003 | P1 | All work sits in 27 stacked, unreviewed and unmerged pull requests; main is unprotected | 4 | **not met** | in progress | yes |
| 01-004 | P1 | Two chat engines answer patients with separate emergency, refusal and retrieval logic | 1 | met | review pending | yes |
| 01-005 | P2 | Two complete interfaces and two extraction pipelines are kept | 6 | met | review pending |  |
| 01-006 | P2 | Packages depend on each other in circles: 26 pairs import each other, partly hidden by late imports | 6 | met | review pending |  |
| 01-007 | P2 | Vital Score, risk rules and program matching read laboratory values only; blood pressure, lifestyle and history never reach them | 7 | **not met** | in progress |  |
| 01-008 | P3 | Five modules repeat the same approval machinery with their own tables, services, interfaces and commands | 6 | met | review pending |  |
| 01-009 | P2 | No style, complexity or Python type check runs in CI; two functions are far too complex | 4 | met | review pending |  |
| 01-010 | P2 | The 203 v1 routes have no machine-readable description, few lists have pages, and some errors are HTML | 6 | partly | in progress |  |
| 01-011 | P2 | An anonymous conversation ends when the web process recycles, after about 1,000 requests from all users together | 6 | met | review pending |  |
| 01-012 | P2 | The browser journey is not part of CI, and one CI job takes 32 to 52 minutes | 4 | met | review pending |  |
| 02-001 | P1 | VITA answers many basic questions badly in the release configuration, and once about the wrong disease | 5 | **not met** | in progress | yes |
| 02-002 | P1 | No medical source has been reviewed by a clinician, so production knowledge answers are empty | 7 | **not met** | in progress | yes |
| 02-003 | P1 | The original chat gives medical content in production although its own release status is "not eligible" | 1 | met | review pending | yes |
| 02-004 | P1 | Knowledge answers can tell people in India to call 9-1-1 | 1 | met | review pending | yes |
| 02-005 | P2 | The original chat misses the refusal for some questions about taking, starting or skipping medicine | 1 | **not met** | in progress |  |
| 02-006 | P1 | Published scores measure support in a source, not usefulness, and the developer wrote every question set | 5 | **not met** | in progress | yes |
| 02-008 | P2 | Hindi and Telugu users get safety messages at best, never an answer | 7 | **not met** | in progress |  |
| 03-001 | P1 | Results can be missing from a read report without any warning | 3 | met | review pending | yes |
| 03-003 | P2 | Common printed names are not recognised: "Glycosylated Haemoglobin (HbA1c)" and "25-OH Vitamin D (Total)" | 3 | **not met** | in progress |  |
| 03-004 | P2 | A readable photo with a strong shadow is refused completely | 3 | **not met** | in progress |  |
| 03-005 | P1 | No real laboratory report has ever been tested | 7 | **not met** | in progress | yes |
| 04-002 | P2 | Two of three cardiovascular equations accept impossible inputs | 3 | met | review pending |  |
| 04-003 | P2 | The published equations sometimes give a lower risk for an older person or a smoker | 7 | met | review pending |  |
| 04-004 | P2 | Age is stored as a number without a date and never grows | 3 | met | review pending |  |
| 04-005 | P1 | No score, rule, limit or risk model has clinical approval or validation in Indian patients | 7 | **not met** | in progress | yes |
| 04-006 | P3 | Conversion factors stand in two files with slightly different numbers | 3 | met | review pending |  |
| 05-001 | P1 | No patient has ever used the product in a study | 7 | **not met** | in progress | yes |
| 05-002 | P2 | Knowledge answers are hard to read: median school grade 11.4 | 5 | **not met** | in progress |  |
| 05-004 | P2 | No person who uses a screen reader has tried the application | 7 | **not met** | in progress |  |
| 05-005 | P3 | VITA suggests personal questions that production always refuses | 5 | met | review pending |  |
| 06-002 | P1 | A person who forgets the password cannot get back in: the reset link leads to a page that does not exist | 2 | met | review pending | yes |
| 06-003 | P1 | Anyone can clear the sign-in limit by sending about 1,000 cheap requests | 2 | met | review pending | yes |
| 06-004 | P1 | Administrators and clinicians sign in with a password only | 2 | met | review pending | yes |
| 06-005 | P2 | If the environment setting is missing, the application starts in development mode | 2 | met | review pending |  |
| 06-006 | P2 | Registration shows whether an e-mail address has an account, and addresses are not verified | 2 | met | review pending |  |
| 06-007 | P2 | Nine known advisories in ChromaDB, orjson and Pillow have no fixed release | 6 | partly | in progress |  |
| 06-008 | P1 | No independent penetration test and no legal privacy review | 7 | **not met** | in progress | yes |
| 06-009 | P3 | The one-year chat cookie is marked Secure only on Render | 2 | met | review pending |  |
| 06-010 | P2 | Keys, audit log and backups depend on the same operator and place | 6 | partly | in progress |  |
| 07-001 | P2 | The container image is 2.05 GB, much of it unused | 6 | met | review pending |  |
| 07-002 | P1 | Capacity is unknown: no expected number of users is agreed and no real host was measured | 6 | **not met** | in progress | yes |
| 07-003 | P2 | One instance runs everything, so a fault or an update stops the service | 6 | met | review pending |  |
| 07-004 | P1 | Nobody would notice a fault: alerts are only written to a log, and no on-call or incident roles exist | 6 | **not met** | in progress | yes |
| 07-005 | P3 | The release label still says 0.13.0 R1-rc.1 | 4 | partly | in progress |  |
| 07-006 | P2 | Health data export passes basic FHIR checks but not the Indian profiles | 7 | **not met** | in progress |  |
| 07-008 | P1 | The PDF library is under AGPL while the repository has no licence and the interface says "UNLICENSED" | 7 | **not met** | in progress | yes |
| 08-001 | P1 | No verified clinician takes part, so all 81 hazards are open and unscored | 7 | **not met** | in progress | yes |
| 08-002 | P1 | Emergency figures in the records are far better than on fresh wording | 1 | met | review pending | yes |
| 08-003 | P1 | India's final guidance on medical device software (July 2026) is not reflected in the regulatory record | 7 | **not met** | in progress | yes |
| 08-005 | P2 | No evaluation set measures how a person in crisis is treated over several messages | 1 | **not met** | in progress |  |
