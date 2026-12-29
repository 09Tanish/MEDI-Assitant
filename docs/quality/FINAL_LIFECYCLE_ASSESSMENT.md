# Final lifecycle assessment (R06)

**Date:** 2026-12-27. **Branch:** `feature/preventvital-r06-lifecycle-assessment`, on top of [#42](https://github.com/09Tanish/MEDI-Assitant/pull/42) (`e34e75f`).
**Authorization:** [record](../../governance/lifecycle_assessment_authorization_2026-12-27.json). No separate specification was supplied; the questions are those of the
[handover](../operations/phase17/R06_HANDOVER.md).

> **Written by the AI system that also built the software. It is a self-assessment: no independent review and no clinical, legal or regulatory approval. Nothing was merged, deployed or switched on.**

## 1. Answer

**The research prototype is finished. The roadmap is not. PreventVital is not ready for patients.**

| Question | Answer |
|---|---|
| Is software work left that must be done before other people look at it? | **No.** Gaps remain, but most need outside messages, reports, reviewers or decisions |
| How many of the 28 milestones are complete? | **0**, because no person has reviewed any of them |
| May it be shown? | Yes, on one computer, with invented people |
| What decides everything after this? | People, not code: a clinical safety officer first |

## 2. The 28 milestones

| State | Number | Milestones |
|---|---:|---|
| **Built.** Tested by the developer, no missed target recorded, no open problem that the developer could solve alone | 10 | 0, 1, 2, 3, 4, 8, 8B, 9, 9B, 11 |
| **Built, with gaps.** A target was missed, a part is blocked, or a problem is open | 14 | 5, 6, 7, 10, 12, 13, 18, 19, 20, 21, 22, 23, 24, 25 |
| **Papers only.** The work itself has not begun | 4 | 14, 15, 16, 17 |
| **Complete.** Built without gaps, reviewed by another person, merged, and everything done that needs others | **0** | – |

Reasons, open problems and tests of each: [matrix](lifecycle/MILESTONE_MATRIX.md). **No percentage is given:** the milestones differ too much in size, and a percentage would hide that the missing part is the
part that makes it safe.

"Built" is no quality mark for patients. Phases 4 to 7 work, but have no approved rule, score or program, so they answer nothing in production.

**Not recorded until now:** the owner accepted 8 built milestones (18 to 25) and the papers of 14 to 17 conditionally. Milestones 0 to 13 (16 with 8B and 9B) never had an acceptance of their own; they served as
[engineering baseline](R1_BASELINE_DECISION.md) and are inside the frozen prototype.

## 3. Do the numbers agree?

The main figures were counted again from the registers and compared with the final evaluation and the reports of phases 14 to 17.

| Figure | Register | Reports |
|---|---|---|
| Weaknesses open | 28 of 28 | agree |
| Hazards open, judged | 83, 0; 7 candidates | agree |
| Audit problems: target met, not met | 30, 28 of 58; 0 formally closed | agree |
| Regulatory blockers open | 15 of 15 | agree |
| Pilot prerequisites met | 0 of 12 | agree |
| Functions locked in production | 12 of 12; 13 of 13 since SEP-5 (2026-12-28), which gave the saved chats of MediBot gates of their own | agree |
| Crisis statements recognised ([figures](../evaluation/EMERGENCY_FIGURES.md)) | 85 of 91 | agree |
| Medical documents | 1,085 of the library **and** 78 entries of MediBot = 1,163 | **counted twice**, below |
| Pull requests | 42 before this one | older pages give the number of their date |

**Corrections of what was said before**

1. **Six earlier pages** write "0 of 1,163 documents and 0 of 78 entries". The 1,163 already contain the 78. The result (nothing is approved) stays the same. Dated reports were not rewritten.
2. The hazard register names "17 stacked pull requests" as a cause. That was true on 2026-12-18. The entry was left, because hazards belong to the safety officer.
3. Ten entries with status "open" in the audit register are strengths, not problems. Problems are 58, not 68.

**Old evidence is intact:** in the four evidence folders no file was changed or removed since the freeze, except the generated index. New files were added.

## 4. What exists and what it cannot do

| Works, shown with invented data | Does not work, or not proven |
|---|---|
| Accounts, consent, encryption, export, deletion also after a restore | Penetration test, legal opinion |
| Reading PDF reports with a check by the person | No real report was ever tested; whole reports without an error 51.4% on made pages |
| Emergency help first, in both chats, also when the rest is stopped | 6 of 91 clear crisis statements missed (RB-1) |
| Answers with their source | 38 of 100 basic questions answered directly; no source approved |
| Release locks, two reviewers for each text | Not checked by an outsider (RB-2, RB-3); no reviewer exists |
| Restore drill, alerts, container | No real host; nobody receives an alert; import of the library slow (PO-06) |

## 5. The smallest first scope

For the safety officer and the regulatory professional to decide. The hours are the developer's guesses from [Phase 14](PHASE14_CLINICAL_VALIDATION_READINESS.md).

| Scope | Useful? | What it needs | Problem |
|---|---|---|---|
| **A. One page with 112, Tele-MANAS and first steps**, no chat | A little; others offer it | Few texts reviewed, operator, wording | Hardly needs this software |
| **B. General information in English**, approved entries only, with emergency help | Yes | About 410 hours of specialists, opinions, security test, people on duty | A chat takes free text, so **RB-1 must be closed** |
| **C. Own reports and readings without judgement** | Yes | Test with real reports, privacy opinion, the data rules, security test | Health data of real people from the first day. The chat stays reachable, so RB-1 counts here too unless the chat is removed, which needs a new decision |
| D. Everything | – | All of phases 14 to 16 | Scores and interpretation are probably medical devices |

**Recommendation: B**, as already proposed in Phase 14. It stores the least about people, and the review of its texts is useful for every later scope. Rough order for more: C, and interpretation or scores last, if ever.

## 6. Go on or stop?

Only the owner can decide. All three are honest results.

| Way | Means | Costs | Fits when |
|---|---|---|---|
| **1. Stay a research prototype** | Freeze, show, publish the method after a licence decision | Almost nothing | No clinician and no institution wants to take part |
| **2. Ask first, then decide (recommended)** | No new functions. Get the three answers of section 7, steps 1 to 3 | Fees of a few people; no server | Patients are the goal, but nobody outside has looked yet |
| 3. Commit to patients now | Studies, pilot, licence | About 3,700 hours for Phase 14 and 2,965 more for a pilot, plus fees and insurance. The pilot can hardly begin earlier than a year after the first contract | An institution, money and responsible people are already there |

**Stop signs for way 2.** Return to way 1 if no safety officer is found in a time that the owner sets, if the crisis test with outside messages fails again after specialists have corrected the wording, or if the
regulatory opinion makes even scope B a device that the owner does not want to license.

More tuning by the same developer is not recommended: the missing evidence has to come from other people.

## 7. Order of the outside steps

| # | Step | Who acts | Why at this place |
|---:|---|---|---|
| 1 | Name a clinical safety officer | Owner | Blocks hazards, limits, reviews and scope |
| 2 | Opinion on the medical device for scope B, with the intended use | Owner, regulatory professional | Can change what is built |
| 3 | Second person with write access reviews the code; protect `main` | Owner, engineer | Without it no version is accepted; needs no patient and no server |
| 4 | Decide the licence (repository, PDF software) | Owner, lawyer | Before the software is given to anybody |
| 5 | First look at crises with outside messages, about 80 hours | Safety officer, psychiatrist, writers | Shows cheaply whether RB-1 can be closed |
| 6 | Review of the 78 entries and the most urgent documents | Clinicians, two for each | Only after 1 and 2 |
| 7 | Operator, privacy opinion, host, people on duty, security test | Owner | Only when 1 to 6 speak for going on |

Letters and forms are ready: [outside review](../review/OUTSIDE_REVIEW_PACKAGE7.md), [checklist for professionals](../regulatory/phase16/EXTERNAL_REVIEW_CHECKLIST.md).

## 8. Unchanged

* 28 weaknesses, 83 hazards, 7 candidates, 28 open audit problems, 15 blockers, every missed target, PO-06, known limitations 1 to 182.
* RB-1 open. RB-2 and RB-3 wait for an independent check.
* Frozen prototype `research-demo-1.0.0`, `b7dc8fb`. `main` `497ef26`, without protection.
* The 12 packages of PreventVital 2.0 stay in the [backlog](../product/PREVENTVITAL_2_UI_UX_RESEARCH.md), not begun.
* No code of the service, medical text, rule, threshold or release gate was changed by this assessment.

## 9. How it was checked

The matrix is written by a program from the registers. It stops when a milestone is missing, when one is called complete, when an open audit problem has no milestone, or when "built" hides a problem that the developer could
solve. A test compares the figures of section 3 with the registers. The assignment of a problem to a milestone, and the gaps, are the developer's judgement.

No old evaluation was run again: the code is the same as in #42, whose 32 checks passed. CI runs all tests again for this branch. Nobody outside has checked this page.
