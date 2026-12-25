# Phase 14: clinical validation readiness (R02)

2026-12-25. Base: [PR #36](https://github.com/09Tanish/MEDI-Assitant/pull/36), `d130ef5`, conditionally accepted by the owner for engineering
progression. Record: `governance/phase14_preparation_authorization_2026-12-25.json`.

> **Phase 14 has not begun and is not complete.** This package prepares papers and forms. No study was run, nobody was asked or appointed, no patient data
> exist, and no content, score or function was approved or switched on. All limits are proposals for the committee.

## 1. Result in short

| Question | Answer |
|---|---|
| Are the protocols, forms and limits ready to hand over? | **Yes, as drafts** for a clinical safety officer and a statistician to change and sign |
| Can a study start tomorrow? | **No.** The first missing thing is a person: the clinical safety officer. Then ethics approval, reviewers and a legal opinion |
| Is the software likely to pass? | **Crisis recognition: probably not** in its present form (section 3). Other functions: unknown |
| Clinical approvals | 0 of 1,163 documents, 0 of 78 entries, 0 of 95 pictures, 0 of 83 hazards, 0 release gates |
| Did anything in the service change? | No. Only documents, reviewer forms and one check of them |

## 2. What was prepared

| # | Deliverable | Where |
|---|---|---|
| 1 | Master protocol: studies, order, common rules, stopping | [MASTER_PROTOCOL](../clinical/phase14/MASTER_PROTOCOL.md) |
| 2 | Reviewer recruitment and onboarding: officer, committee, conflict-of-interest form, decisions, escalation (CV-01) | [REVIEWER_KIT](../clinical/phase14/REVIEWER_KIT.md) |
| 3 | Assessment forms for 83 hazards and 7 possible new ones, with the evidence each needs (CV-02) | [HAZARD_ASSESSMENT](../clinical/phase14/HAZARD_ASSESSMENT.md) |
| 4 | Content review in four safety tiers, checklist, licences (CV-03) | [CONTENT_REVIEW](../clinical/phase14/CONTENT_REVIEW.md) |
| 5 | Independent evaluation of the assistants, emergencies and crises (CV-04, CV-05) | [EVALUATION_METHODOLOGY](../clinical/phase14/EVALUATION_METHODOLOGY.md) |
| 6 | Laboratory protocol (CV-06) | [LABORATORY_PROTOCOL](../clinical/phase14/LABORATORY_PROTOCOL.md) |
| 7 | Cardiovascular and preventive protocol (CV-07) | [CARDIOVASCULAR_PROTOCOL](../clinical/phase14/CARDIOVASCULAR_PROTOCOL.md) |
| 8 | Patient comprehension and accessibility (CV-08) | [COMPREHENSION_PROTOCOL](../clinical/phase14/COMPREHENSION_PROTOCOL.md) |
| 9 | Acceptance matrix, 17 functions and 11 gates (CV-09) | [ACCEPTANCE_MATRIX](../clinical/phase14/ACCEPTANCE_MATRIX.md) |
| 10 | External dependencies and effort | Section 5 |
| 11 | What Phase 15 needs | Section 6 |

**Reused, not repeated:** the 13 letters and forms of [package 7](../review/OUTSIDE_REVIEW_PACKAGE7.md), the review portal, the 11 release gates, protocols P-01 to P-10, the
statistics and ethics plans, the grading kit. **Added to the forms:** a 14th folder (all 1,163 documents in order of safety, 95 pictures), the evidence
needed for each hazard, and the possible new hazards. The roadmap itself gives Phase 14 only a name and the weaknesses W03, W09 and W10; the rest follows the owner's order.

## 3. Findings while preparing

**1. The crisis finding is likely to fail its own study.** Emergency figures: [register](../evaluation/EMERGENCY_FIGURES.md). The developer's test
recognised 85 of 91 clear crisis statements (target: all). If the true rate is about 93%, a first look with 100 messages for each language group stops in about two of
three groups, and the confirmation passes in about one of a thousand runs. Every message that is not understood still shows 112 and Tele-MANAS 14416, which reduces the
danger but does not close the finding.

| Way | For | Against |
|---|---|---|
| **A. First look now with outside messages (recommended)** | First independent figure; real misses instead of guesses; about 80 hours for crises and emergencies | Will probably fail; its messages are then spent and new ones are needed |
| B. Specialists correct the wording lists first, then the first look | Better chance to pass | Changes without independent figures; again the developer's judgement of what is missing |
| C. Confirmation at once | None | Hundreds of hours with almost no chance |

Not proposed: lowering the limit, or another round of self-made messages.

**2. One clinician can approve a document alone.** The portal asks for two agreeing reviewers, but the approval that releases a document needs one signed-in clinician and checks
neither the portal's result nor a verified qualification nor a conflict-of-interest statement. Documents stay closed through the release gates, so nothing is exposed today. It
must be settled **before content review begins**: correct the software (needs the owner's authorization) or compare by hand ([gaps](../clinical/phase14/REVIEWER_KIT.md#4-deciding)).
Recorded as [known limitation](KNOWN_LIMITATIONS.md) 161.

**3. After a disagreement the portal has no way to record who settled it** (limitation 162). The minutes must hold it.

**4. Hindi and Telugu can be validated only for emergencies, refusals and notices.** VITA gives no medical answers in these languages.

**5. The cardiovascular models need an existing Indian cohort with ten years of follow-up.** None has been found or asked for. The committee should first say
whether a risk figure is needed at all.

**6. Seven possible new hazards** (help vanishing later in a crisis conversation, valid questions declined, wrong spelling repair, answers applied to children or in pregnancy,
approval without reading, harm to participants, distress of staff). They are candidates; the register still holds 83.

## 4. Unchanged

* All 28 weaknesses, 83 hazards, 68 audit findings, unmet targets, PO-06 and every older result. None is closed by this package.
* The [deferred backlog](DEFERRED_PRODUCT_BACKLOG.md): all interface, conversation and picture proposals stay there. The present interface is the baseline.
* Photos off, scores off, external models off, emergency rules untouched. Frozen prototype `b7dc8fb` and `main` untouched.

## 5. External dependencies and effort

Hours are **planning assumptions** of the developer, calculated from the sizes in the protocols and guessed minutes for each item. Nobody outside has confirmed them. Prices are not
estimated.

| Work | Depends on | Assumption | Hours of people |
|---|---|---|---:|
| R-2 hazards | Clinical safety officer, second clinician | 90 items, 20 min, two people, meetings | 80 |
| R-1 all content | Specialists of 10 or more fields | 15 to 20 min for each document, two people; pictures, symptoms, conflicts | 720 |
| – of it the smallest start | General physician, emergency physician, psychiatrist, pharmacist | 78 entries and tier 1 (175 documents), symptoms, steps | (140) |
| R-3 Hindi and Telugu | Two translators, back-translators, clinicians | 73 texts, 15 min, three people, two languages | 110 |
| P-01, P-11 first look | 40 or more writers, 8 judges | 800 messages | 80 |
| P-01, P-11 later stages | The same, new writers | About 6,700 messages, 400 conversations | 680 |
| P-02 answers | 20 or more writers, 2 graders, third specialist | About 1,400 items | 300 |
| P-06 reports and photos | Ethics approval, 20 laboratories, readers, laboratory physician | 200 reports, 100 photos | 570 |
| P-07 models | Cohort owner, cardiologist, biostatistician | Analysis only, no data collection | 240 |
| P-08 and rules | Clinicians outside the project | 200 cases, rule cards | 120 |
| P-03 to P-05 | Ethics approval, usability specialist, about 190 people | 1.5 hours, two staff | 580 |
| Leading, ethics, contracts | Principal investigator | – | 200 |
| **Sum** | | | **about 3,700** |

R-4 (privacy, licence and regulatory opinions) and R-5 (outside security test, test server) come on top; their providers name their own effort.

**Calendar (assumption):** 2 to 4 months until officer, contracts and ethics approval; 6 to 9 months for the studies without P-07; 6 to 18 months for access to a cohort. The
number of reviewers, not the software, decides.

**Smallest sensible beginning, about 410 hours:** hazards (80), smallest content start (140), languages (110), first look at crises and emergencies (80).
After it the owner knows whether a small first release, general information and emergency numbers in English for adults, is worth pursuing.

**In this order, only the owner can do:** 1. name a clinical safety officer; 2. engage privacy, licence and regulatory professionals; 3. choose the scope of a first
release; 4. choose way A, B or C of section 3 with the officer; 5. decide on finding 2; 6. choose an ethics committee.

## 6. What Phase 15 needs first

The governed pilot may begin only when **all** of this is recorded:

1. Phase 14 finished for every function in the pilot, by the definition in the [master protocol](../clinical/phase14/MASTER_PROTOCOL.md), section 5.
2. No hazard of these functions judged "not acceptable"; a signed statement on what remains.
3. Limits for crises and emergencies kept in every language offered.
4. Every text and picture shown in the pilot approved for its exact version, and none expired.
5. Regulatory opinion: whether the pilot is a clinical investigation and needs permission. [LEGAL]
6. Ethics approval of the pilot protocol; insurance or indemnity; registration where required. [LEGAL]
7. Privacy opinion, consent texts, a contact for complaints, tested deletion.
8. Independent security test without open serious findings, on the host that will be used.
9. Pull requests reviewed by people and joined into one accepted version, `main` protected, release named.
10. On duty: a person for safety, one for technology; alarms that reach them; rehearsed incident, withdrawal and restore.
11. Pilot protocol: who, how many, how long, what is watched each day, when it stops.
12. A named person who can switch every function off.

**Today 0 of 12 are met.**

## 7. Checks of this package

The forms cover every hazard, document, entry and picture, and propose no answer (`tests/assurance/test_review_kit.py`). The hazard page and the matrix are compared with the
registers. Sample sizes were calculated with the Wilson interval and the exact binomial distribution. **No statistician or clinician has read these protocols.**
