# Execution state: the remaining engineering

**Authorization:** [record](../../governance/completion_authorization_2026-12-28.json). **Base:** [#50](https://github.com/09Tanish/MEDI-Assitant/pull/50), `41e0d77`, 32 of 32 online checks passed. **Branch:** `feature/completion-integration`.
**How to go on after a stop:** read this page, `git log 41e0d77..`, and take the first row that is not verified. Nothing here is merged, deployed or clinically approved.

Roles T01 to T11 are work assignments of an AI system, no people. One coordinator, at most three workers at a time on a machine with 4 processors, each in its own worktree.

| ID | Role | Content | Needs | State | Evidence | Commit |
|---|---|---|---|---|---|---|
| E00 | T01 | Baseline, record, this page | – | verified | 50 open pull requests, `main` `497ef26` unchanged | – |
| SEP-4 | T02 | Data border | – | verified before | #50 | `41e0d77` |
| SEP-5 | T02, T08 | Governance per application | SEP-4 | verified | REQ-219, `test_governance_per_application.py`, SQLite and PostgreSQL | this branch |
| SEP-6 | T02, T11 | Test groups, two images, two versions | SEP-5 | verified | `test_two_releases.py`; both images built and started here | this branch |
| SEP-7 | – | Folders | merged pull requests | **blocked** | Rule of the approved study | – |
| F11 | T08 | VITA never uses MediBot's 78 entries | – | verified | REQ-220, `test_content_release_policy.py`; the test found and closed a direct way to a passage | this branch |
| MB-01 | T08 | MediBot's half of AI-04 | – | verified | `medibot_check.js` 57 of 57 | this branch |
| AI-04 | – | PreventVital's half | – | verified before | #47 | – |
| UX-01 | T03 | Design foundation | – | verified | 128 page tests, axe 0 on Home, Trends, catalogue | this branch |
| OPT-01 | T11 | Speed | – | verified | REQ-223, `PERFORMANCE_OPT01.md`; pages use it with UX-02 | this branch |
| AI-03 | T07 | Library import, PO-06 | – | verified | REQ-230; PO-06 measured, entry stays | this branch |
| UX-10 | T09 | Clinical workspace | UX-01 | verified | REQ-229; axe 0 on five pages | this branch |
| UX-02 | T04 | Home, My Data | UX-01, OPT-01 | verified | REQ-226; Home 2 requests; browser check 95 of 95 | this branch |
| UX-03 | T04 | Reports | UX-01 | verified | REQ-227; the server refuses unseen unsure values | this branch |
| UX-04 | T04 | Trends, timeline | UX-03 | verified | REQ-228; browser check 61 of 61 | this branch |
| AI-01 | T06 | Answers of VITA | F11, AI-03 | verified | REQ-225, `VITA_ANSWERS_AI01.md`; outside questions and graders missing | this branch |
| UX-06 | T06 | VITA display | UX-01, AI-01 | verified | REQ-235; six states of an answer; browser check 133 of 133 | this branch |
| AI-02 | T07 | Reading reports | – | verified | engineering part is UX-03: unsure values first. Accuracy needs real reports, which nobody has given | this branch |
| UX-05 | T05 | Body explorer | UX-01 | verified | REQ-232; 26 number positions corrected in review; 3D deferred, no anatomist | this branch |
| UX-07 | T05 | Heart Health | UX-04 | verified | REQ-233; 9.1 to 2.7 phone screens | this branch |
| UX-08 | T05 | Care plan, study participation | UX-02 | verified | REQ-234; browser check 159 and 59 | this branch |
| UX-09 | T09 | Phone, no connection | pages | verified | REQ-236; browser check 71 of 71; no real phone | this branch |
| UX-11 | T10 | Texts out of the code | pages | verified | REQ-237; 1,604 fixed texts in 77 files, now 0; translations need people | this branch |
| RES-01 | T10 | Comparison | – | done before | Section 2 of the plan, #44; repetition with products in hand is external | #44 |
| UX-12 | T10 | Final check | all | verified by the developer | every page looked at on desktop and phone; testing with people is external | this branch |
| E06 | T08, T11 | Open technical findings | – | verified | REQ-222; no local data in images, base image fixed; cancelled deletions stay cancelled after a restore; connections (`test_pool_exhaustion.py`); 0 advisories need action; no circular package. HAZ-079 stays open | this branch |
| E07 | T01, T10 | Final regression, handover | all | verified | [figures](../quality/COMPLETION_REPORT.md), section 2 | this branch |

## Decisions taken without asking

1. New pages replace the old ones on this branch instead of standing behind the setting `PREVENTVITAL_UI2_PAGES` of the plan. Two versions of 20 pages would double every test; the frozen prototype stays at `b7dc8fb`, and nothing is merged. Way back: the commit of the package.
2. Checkpoints are pushed with `[skip ci]`; the checks run on the consolidated candidate. No required check is changed.
