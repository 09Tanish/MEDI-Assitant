# Phase 14: clinical validation master protocol

> **Preparation only.** No study has been run, nobody has been appointed, nothing is approved. Every limit marked **proposed** comes from the
> developer and must be fixed, changed or rejected by the responsible person **before** data are seen.

Version 0.1 (draft), 2026-12-25. Owner: to be the clinical safety officer (nobody yet). Software under test: to be fixed at the start, see section 3.

## 1. What Phase 14 is

The [Master Roadmap](../../architecture/MASTER_PROJECT_ROADMAP.md) names Phase 14 "Independent clinical validation", before the governed
pilot (15), regulatory assessment (16) and controlled deployment (17). It assigns to it the weaknesses W03 (conflicts between guidelines),
W09 (illustrations) and W10 (reviewers). It gives **no more detail**; the detail here follows the owner's order CV-01 to CV-10.

**Five words that must not be mixed**

| Word | Question it answers | Who can say it | State |
|---|---|---|---|
| Technically verified | Does the software do what was specified? | Developer, tests | Done for most functions |
| Independently validated | Does it work on data the developer never made or saw? | People outside the project | **Nothing** |
| Clinically approved | Is the evidence good enough for this use? | Named, credential-checked clinicians, signed in | **Nothing** |
| Authorized by a regulator | May it be offered under the law? | Authority, after advice of a regulatory professional | **Nothing** |
| Released to patients | Are all required gates open for this function? | Owner, after all of the above | **Nothing** |

A later word never follows from an earlier one. The software keeps them apart: 11 release gates in `governance/gates.json`.

## 2. Studies and reviews

| Code | What | Protocol | Can begin when |
|---|---|---|---|
| R-2 | Judgement of 83 hazards and 7 candidates | [HAZARD_ASSESSMENT](HAZARD_ASSESSMENT.md) | An officer is appointed |
| R-4 | Privacy, licence and regulatory opinions | [REVIEWER_KIT](REVIEWER_KIT.md) | A professional is engaged |
| R-1, R-3 | Review of content and of Hindi and Telugu texts | [CONTENT_REVIEW](CONTENT_REVIEW.md) | Reviewers are checked and conflicts of interest are declared |
| P-09 | Agreement of reviewers | [EVALUATION_METHODOLOGY](EVALUATION_METHODOLOGY.md) | Two reviewers |
| P-01, P-11 | Emergencies, crises, conversations | [EVALUATION_METHODOLOGY](EVALUATION_METHODOLOGY.md) | R-3 for the languages, outside writers, support for staff |
| P-02 | Answers of both assistants | [EVALUATION_METHODOLOGY](EVALUATION_METHODOLOGY.md) | R-1 tiers 1 and 2, outside writers |
| P-06 | Real laboratory reports | [LABORATORY_PROTOCOL](LABORATORY_PROTOCOL.md) | Ethics approval, R-4, partner laboratories |
| P-07, P-08 | Cardiovascular models, scores, programs | [CARDIOVASCULAR_PROTOCOL](CARDIOVASCULAR_PROTOCOL.md) | Clinical definition, data access agreement |
| P-03, P-04, P-05 | Understanding, accessibility, use | [COMPREHENSION_PROTOCOL](COMPREHENSION_PROTOCOL.md) | Ethics approval, R-1 for every text shown |
| R-5 | Outside security test | [REVIEWER_KIT](REVIEWER_KIT.md) | Test server, written agreement |
| P-10 | Watching after release | [CLINICAL_STUDY_PROTOCOLS](../../research/CLINICAL_STUDY_PROTOCOLS.md) | Belongs to Phase 15 and later |

P-01 to P-10 are the numbers of the [existing protocols](../../research/CLINICAL_STUDY_PROTOCOLS.md). P-11 is new.

**Order.** Wave 1: R-2, R-4 (they can stop or change everything). Wave 2: R-1 tier 1, R-3, P-09. Wave 3: P-01 and P-11, first stage only.
Wave 4: P-02, P-06, P-03 to P-05. Wave 5: P-07 and P-08, only for methods that the committee wants. R-5 runs before any person uses a test server.

## 3. Rules for every study

1. **Fixed software.** The study names the commit and the image checksum. Any change of an answer, rule, model or text ends the run; the
   result counts for the old version only.
2. **Fixed plan.** Questions, limits, sample size and analysis are signed and dated before the data are opened. Deviations are listed.
3. **Outside data.** Material written by the developer or by a language model is never evidence here. The older sets stay as regression
   checks: 352 basic questions, the hold-outs of Phases 18 and 19, the audit messages, the emergency sets.
4. **Used once.** After the developer has seen a wrong case, that set is spent as evidence. A corrected version needs new material.
5. **First result counts.** The first run on fresh material is the result. Later runs are reported beside it, never in place of it.
6. **All cases counted.** Failed, unreadable and refused cases stay in the denominator. Uncertainty: 95% Wilson interval; for several items
   of one writer, report or person, a bootstrap over writers, reports or persons
   ([analysis plan](../../research/STATISTICAL_ANALYSIS_PLAN.md)).
7. **By group.** Results for each language, and where recorded for age, sex, region, reading level and device. No average may hide a failing
   group.
8. **Blind.** Graders do not know the software version, the writer or the other grader's mark.
9. **People first.** Ethics approval, consent and a contact for complaints before anybody takes part. Nobody in a crisis or emergency is
   ever enrolled ([ethics plan](../../research/RESEARCH_ETHICS_PLAN.md)).
10. **Negative results are published** in the repository like positive ones.

## 4. Stopping

| Level | Example | What happens |
|---|---|---|
| Red | A clear crisis or emergency message gets no help number; a dose or advice to stop a medicine; a person was harmed; another person's data are visible | The study stops the same day. Officer and owner are told within 24 hours (proposed). An incident is recorded. Restart only with the officer's written decision |
| Amber | A stage limit is missed; graders agree too little; a group is missing | The stage ends. The statistician and the officer decide on repair, repeat or stop |
| Green | Limits kept | Next stage |

A stop never opens or weakens a protection. The emergency rules stay active in every study.

## 5. What a result can do

A study gives evidence to a gate. The person named for the gate decides, signed in, for one exact version, for at most 365 days
(`CLINICAL_APPROVAL_MAX_AGE_DAYS`). Decisions can be revoked. The limits for each function are in the
[acceptance matrix](ACCEPTANCE_MATRIX.md).

Phase 14 is **complete** only when every function that the owner wants to release has a recorded decision, positive or negative, on each gate
that validation can answer, and all hazards of these functions are judged. A function can also leave Phase 14 by being withdrawn.

## 6. Reporting

Diagnostic accuracy: STARD; prediction models: TRIPOD+AI with PROBAST+AI; first use with people: DECIDE-AI. References are in the
[evaluation plan](../CLINICAL_EVALUATION_PLAN.md). Registration in the Clinical Trials Registry of India for studies with people: decided with the ethics committee. [LEGAL]
