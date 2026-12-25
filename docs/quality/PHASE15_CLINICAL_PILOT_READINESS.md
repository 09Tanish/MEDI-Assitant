# Phase 15: is a clinical pilot ready to begin? (R03)

2026-12-25. Preparation only, on top of [pull request 37](https://github.com/09Tanish/MEDI-Assitant/pull/37) (`c803fd4`). Owner's decision: `governance/phase15_preparation_authorization_2026-12-25.json`.
Plan for machines: `governance/phase15_pilot_plan.json`.

> **No. The pilot cannot begin.** 0 of 12 prerequisites are met, 0 of 9 functions are eligible, three release blockers are open and nobody outside the project has been engaged.
> What exists now are the papers with which an investigator, an officer, a committee and a lawyer can begin their work. **No clinician, statistician, lawyer or ethics committee has read them.**

> **Added later on 2026-12-25:** SG-1 to SG-8 and SG-10 were built and tested by the developer ([correction package](CLINICAL_GOVERNANCE_CORRECTION.md)). RB-2 and RB-3 wait for an independent
> check and the officer's signature; RB-1, SG-9 and SG-11 are open. The text below is the state before.

## 1. What was prepared

| | Asked for | Where |
|---:|---|---|
| 1 | Master protocol: five stages, objectives, people, comparison, judging (CP-01, CP-02) | [PILOT_PROTOCOL](../clinical/phase15/PILOT_PROTOCOL.md) |
| 2 | Ethics kit (CP-03) | [ETHICS_KIT](../clinical/phase15/ETHICS_KIT.md) |
| 3 | Recruitment and consent templates (CP-03) | [CONSENT_TEMPLATES](../clinical/phase15/CONSENT_TEMPLATES.md) |
| 4 | Safety monitoring plan (CP-04) | [SAFETY_PLAN](../clinical/phase15/SAFETY_PLAN.md) |
| 5 | Statistical analysis plan (CP-02) | [STATISTICAL_PLAN](../clinical/phase15/STATISTICAL_PLAN.md) |
| 6 | Operations manual (CP-06) | [OPERATIONS_MANUAL](../clinical/phase15/OPERATIONS_MANUAL.md) |
| 7 | Eligibility matrix, acceptance gates, twelve prerequisites (CP-05, CP-08) | [ELIGIBILITY_MATRIX](../clinical/phase15/ELIGIBILITY_MATRIX.md) |
| 8–10 | Resources and costs, outside dependencies, Phase 16 (CP-09) | [RESOURCES_AND_DEPENDENCIES](../clinical/phase15/RESOURCES_AND_DEPENDENCIES.md) |
| – | Governance gaps, seven candidate hazards (CP-07) | Sections 3 and 4 here |

Phase 14 protocols, incident procedure, backup, monitoring and privacy papers are linked, not copied.

## 2. The proposal in short

* **Five stages.** S1 demonstration with synthetic data → S2 old reports without identity → S3 clinicians judge → S4 usability with synthetic records → **S5 the pilot**. S1 to S4 are Phase 14. Any stage can be the last.
* **S5:** 180 adults join so that about 150 finish; 6 weeks each; first 10, then 40, then 130, with a safety meeting before each step.
* **Main question:** do fewer than 5% have a serious safety problem connected with the service? At most 2 people may. An event of 1 in 100 is missed by about 22% of such pilots: **the pilot can find common harm, not prove safety.**
* **Smallest scope:** approved general information, own reports and readings, emergency help, in English. No interpretation, score, risk figure, program suggestion or photo.
* **Not claimed:** better health or any medical effect.

## 3. Release blockers

| | Finding | Blocks | Closed by |
|---|---|---|---|
| **RB-1** | **Crisis recognition: 85 of 91 clear statements in the developer's test; target all** (AUD-00-008, [figures](../evaluation/EMERGENCY_FIGURES.md)) | S5 as a whole | P-11 with outside messages, in each language, and the officer's signature. **No waiver** |
| **RB-2** | **One signed-in clinician can approve a document alone** (known limitation 161) | Content review, so S4 and S5 | SG-1 to SG-4 below |
| **RB-3** | **Reading of reports, health records and saved conversations work in production whatever the gates say.** The register calls them `release_checklist`: reported, never refused. This was known, but a pilot in which "unapproved functions stay restricted" cannot rest on it (known limitation 164) | S5, public server | SG-5, or a written decision to leave these functions out of the version for the pilot |

### Prerequisites for a sound approval (CP-07)

A specification. **Nothing was changed in the software**; the owner authorizes it separately. It can be built and tested without clinicians.

| | Required | Proof |
|---|---|---|
| SG-1 Two reviewers | A document becomes "approved" only when the review portal holds agreeing decisions of at least two different people for **this exact version** | Test: one approval → refused; two by the same person → refused; text changed afterwards → approval gone |
| SG-2 Qualification | Each has a qualification checked by another person against the register of the profession, not expired, **in the subject of the text** | Test: missing, expired, foreign subject, self-checked → refused |
| SG-3 Conflict of interest | Declaration for this text, not older than 12 months; a declared conflict excludes | Test: missing, old, declared → refused |
| SG-4 Accountability | Who decided, who settled a disagreement and why, signature, time; no name typed by hand; approval ends on a date; reason also for a "yes" | Test: a third person settles; one of the two may not |
| Existing approvals | Must be decided again under the new rule | There are 0 clinical approvals, so nothing is lost |

**Until SG-1 to SG-4 are done**, reviews are decided on the signed forms of the [reviewer kit](../clinical/phase14/REVIEWER_KIT.md), nobody uses the button "approve", and the approval of a single person counts for nothing.
A real person still can approve without reading (CAND-05); software alone does not solve that.

### Further gaps of the software (needed before S5)

SG-6 registration for invited persons only · SG-7 no age check · SG-8 no single switch that leaves only emergency help · SG-9 incident report without study number, seriousness, relation and deadline ·
SG-10 no download of all data of one person · SG-11 no signal to a doctor on duty, no logged reading of chats with consent. Known limitation 165.

SG-11 needs care: a doctor who may read chats is new access to private messages. The privacy professional and the committee decide first whether it is wanted at all.

## 4. Seven candidate hazards for the clinical safety officer

Status unchanged: **candidates, not judged, not added to the 83.** New is only what they mean for a pilot. No severity or probability is proposed.

| | Candidate | In the pilot | Question for the officer |
|---|---|---|---|
| CAND-01 | Crisis help is shown once and is missing later | Person writes alone at night | Must help stay visible until the end of the conversation? |
| CAND-02 | A valid question stays unanswered | Person searches elsewhere or gives up | From how many refusals on is this a harm? |
| CAND-03 | Spelling repair changes the meaning | Real people misspell medicine names | Always ask back for names of medicines? |
| CAND-04 | A general answer is applied to a child, in pregnancy or kidney disease | Participants ask for relatives | Is exclusion enough, or must the answer say so? |
| CAND-05 | A review is recorded without real reading | Wrong text becomes "approved" | How is attention checked? |
| CAND-06 | A participant acts on unreviewed content | Production locks do not work on a test server | May S4 show any unreviewed sentence? Proposal: no |
| CAND-07 | Work with crisis messages distresses people | Doctors on duty, judges, writers | Which support, how many hours at most? |

## 5. Developer's tests and evidence

The [acceptance gates](../clinical/phase15/ELIGIBILITY_MATRIX.md#4-acceptance-gates) have a column for each. The column "independent evidence" says **none** in every line. Four developer's results miss their target even in the easier
setting: crisis statements 85 of 91, crisis conversations 47 of 50, refused medicine questions 45 of 50, direct answers 38 of 100.

## 6. Effort

S3 and S5 need about **2,965 hours**, on top of about 3,700 for Phase 14. No total in rupees is given, because no offer exists; the [table](../clinical/phase15/RESOURCES_AND_DEPENDENCIES.md#2-costs) has the amounts and empty places for prices. S5 can hardly begin
earlier than one year after the first signed contract. Of 18 outside dependencies, 0 are under contract.

## 7. What only the owner can do, in this order

1. Name a clinical safety officer (D-01).
2. Find an institution and a principal investigator (D-04).
3. Ask a regulatory and a data-protection professional (D-06, D-07), first: is S5 a clinical investigation?
4. Decide whether SG-1 to SG-5 may be built. This is the only useful work that needs nobody outside.
5. Let people review and join the open pull requests (D-15).
6. Begin with the first look at crises (Phase 14, about 80 hours). **If it fails, everything after it waits.**

## 8. Law and guidance: what is certain

Read by the developer, not by a lawyer: the ICMR guideline on AI, 2023 (its checklist orders the ethics kit); the pages on clinical investigations in a copy of the Medical Devices Rules 2017; an extract of
the clinical trials rules; the official summary of the DPDP Rules. Three points matter most **if** PreventVital is a medical device [LEGAL]:

* The investigator reports a serious event within **48 hours of the event**, with an analysis within 14 days.
* Registration with the Clinical Trials Registry comes before the first participant.
* The exemption for academic studies speaks of *licensed* devices. PreventVital has no licence, so permission would probably be needed.

**Not checked:** later amendments, the DPDP Rules themselves, the CDSCO guidance of July 2026, how long study records are kept. No compliance is claimed.

## 9. Not changed

* 28 weaknesses, 83 hazards, 7 candidates, 68 audit findings, PO-06, all unmet targets and earlier results. None closed or lowered.
* The 12 prerequisites: same list, **0 met**.
* Service, interface, medical contents, rules, gates: no line changed. Photos, scores and outside models stay off.
* Frozen prototype `b7dc8fb`, earlier pull requests, `main`. Nothing merged or deployed. Nobody was asked to take part in anything.
* [Deferred backlog](DEFERRED_PRODUCT_BACKLOG.md) with UX-01 to UX-19. **A document named "PreventVital 2.0" or a component research backlog is not in the repository.** If it exists elsewhere, it has to be supplied; nothing was
  removed or replaced here.

Checks: `tests/assurance/test_phase15_plan.py` compares the matrix with the registers and fails if a prerequisite is marked as met without evidence. Sizes were calculated with the Wilson interval and the exact binomial distribution.

**Work stops here.**
