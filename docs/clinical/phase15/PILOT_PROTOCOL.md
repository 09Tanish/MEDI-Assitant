# Clinical pilot: master protocol (CP-01, CP-02)

> **Preparation only.** Nobody was recruited, no study was begun, nothing is approved. Every size, limit and deadline marked **proposed** comes from the
> developer. A clinician, a statistician, an ethics committee and a lawyer must check, change or reject it first.

Version 0.1 (draft), 2026-12-25. Principal investigator, sponsor, site, ethics number, registration number: **none yet**.
Builds on the [Phase 14 protocols](../phase14/MASTER_PROTOCOL.md); their rules for all studies (fixed version, outside data, first result counts) hold here too.

## 1. Five stages

Stages S1 to S4 give the evidence of **Phase 14**. Only **S5 is the pilot of Phase 15.** A stage never begins because the one before it "looked good": it begins
when each entry line is signed.

| Stage | Who takes part | Purpose | Entry: all of | Exit: go on only if |
|---|---|---|---|---|
| **S1** Demonstration, synthetic data | Staff | Show the committee what exists; try the forms | Fixed version; synthetic data only; test server not public | Officer and investigator have seen each function; open questions listed; no claim about accuracy is drawn |
| **S2** Retrospective, de-identified data | Nobody; old data | Reading of reports ([P-06](../phase14/LABORATORY_PROTOCOL.md)); risk models if wanted ([P-07](../phase14/CARDIOVASCULAR_PROTOCOL.md)) | Ethics decision, also on waiver of consent; data agreement; privacy opinion; identity removed at the source | Limits of the Phase 14 protocol kept |
| **S3** Supervised by clinicians | 8 or more clinicians outside the project | Would a clinician let a patient read this? | Officer appointed; content of tiers 1 and 2 approved; P-02 passed; dual review enforced (RB-2) | At least 189 of 200 cases acceptable to both judges; **no** dangerous case; every hazard of the functions judged |
| **S4** Controlled usability | Volunteers, synthetic records | Do people understand it and find help? ([P-03 to P-05](../phase14/COMPREHENSION_PROTOCOL.md)) | Ethics approval; consent forms approved; every text shown approved; clinician within reach | Limits of P-03 to P-05 kept; no blocker for screen-reader users |
| **S5** Prospective pilot | Adult volunteers, own records, 6 weeks | Is it safe and workable in daily life? | S1 to S4 closed; all [12 prerequisites](ELIGIBILITY_MATRIX.md#5-the-twelve-prerequisites); **all release blockers closed**; first safety meeting held | Section 6 |

**Crisis recognition blocks S5 as a whole** (RB-1). The developer's test found 85 of 91 clear crisis statements (target: all; [figures](../../evaluation/EMERGENCY_FIGURES.md)). It can be
closed only by P-11 with outside messages in every language offered. Nobody may waive it: not the owner, not the investigator, not by a line in the consent form.

**Any stage can be the last.** Ending after S2 or S4 with a published negative result is a proper end.

## 2. Objectives and hypotheses

| | Objective | Hypothesis or question | Stage |
|---|---|---|---|
| **Primary** | Safety in daily use | Fewer than 5% of participants have a serious safety problem connected with the service | S5 |
| Secondary 1 | Understanding of one's own report | Right answers rise from paper alone to paper with the service | S4, S5 |
| Secondary 2 | False reassurance | At most 7 of 150 (upper 95% limit 10%) say "I am healthy" or "I need no doctor" because a value lies inside the printed range | S4, S5 |
| Secondary 3 | Workable | At least 80% finish the 6 weeks; most critical tasks done alone | S5 |
| Secondary 4 | Reading of reports | Wrong confirmed values in each 100 results | S2, S5 |
| Secondary 5 | Emergency help | Every use of the help is looked into: right, late, wrong, missing | S5 |
| Exploratory | Use, questions asked, visits to a doctor, worry | Description only | S5 |

**Not claimed by any result:** better health, fewer heart attacks, saving of cost, correct diagnosis. The pilot is too small and too short.

## 3. Design of S5

One group, no blinding, 6 weeks for each person: 4 weeks of use, a talk at the end, a call 2 weeks later. No patient is denied anything: usual care goes on.
A comparison group is not proposed, because the main question is safety. If the committee wants to know whether the service *helps*, that is a randomized
study after the pilot.

**Starting slowly**

| Step | People | Then |
|---|---:|---|
| 1 | 10 | Pause of 1 week, safety meeting, written decision |
| 2 | 40 more | Pause, safety meeting, written decision |
| 3 | 130 more | Safety meeting every 4 weeks |

180 people join, so that about 150 finish if one in six leaves.

**What the participants get (proposed smallest scope):** general information from approved documents, storing and viewing their own reports and readings, emergency
numbers. In English, on phone or computer. **Not:** interpretation, scores, risk estimates, program suggestions, personal AI answers, photos of reports.
The [eligibility matrix](ELIGIBILITY_MATRIX.md) says what each function would need.

## 4. Who can take part in S5

| In | Out |
|---|---|
| Age 18 to 75 | Younger; pregnant or within 6 weeks after birth |
| Reads English well enough for the texts (short test) | Cannot consent alone |
| Own phone or computer with internet | Emergency or hospital stay in the last 30 days, or unstable illness by the study doctor's judgement |
| Has a laboratory report as PDF from the last 12 months | Suicidal thoughts now or treatment for a crisis in the last 12 months: asked with care by a trained person; a yes leads to help, not merely to exclusion |
| Has a doctor or clinic to turn to | Works for the project or is dependent on an investigator |
| Can be called by phone | Takes part in another study that could be disturbed |

**Fairness.** These limits leave out people who most need simple information: those who read no English, own no phone or report, or are older than 75. This
is a safety choice for a first pilot and **no result may be applied to them.** Aim for (proposed): 40 to 60% women, at least 25% aged 60 or older, at least 25% with
low health literacy, two sites, one outside a large city.

## 5. Recruitment, comparison, judging

**Recruitment.** By a coordinator at the clinic, never by the treating doctor in person, with the approved notice only ([texts](CONSENT_TEMPLATES.md)). No online advertising, no reward for
staff for each participant. At least 24 hours to think. Everybody asked is counted, with the reason for a no when it is given.

**Comparison.** *Within a person:* at the start they explain a synthetic report on paper; at the end a different one of equal difficulty with the service. The two reports are
exchanged between halves of the group. A gain can also come from practice, so S4 tests the same with a random order. *With the past:* figures of the Phase 14 studies are shown beside, never pooled.

**Judging.** Two clinicians outside the project judge every safety event and a random 20% of answers and confirmed reports, each alone, without the other's mark. A third
decides. Judged: serious or not; connected with the service (certain, likely, possible, unlikely, no); could it have been avoided. Agreement as in
[P-09](../phase14/EVALUATION_METHODOLOGY.md#8-p-09-agreement-and-settling). Until settled the more serious mark counts.

**S3 in detail.** 200 cases: 120 questions, 50 synthetic or de-identified reports, 30 emergencies, crises and refusals. Clinicians see input and output as a patient would.
Each case is judged by two: acceptable · acceptable with a change · not acceptable · **dangerous**. No output reaches a patient. 189 of 200 puts the lower limit at 90%.

## 6. When is the pilot a success

| Result | Proposed meaning |
|---|---|
| At most 2 of 150 with a serious connected safety problem, **and** no event of level red ([safety plan](SAFETY_PLAN.md)), and secondary 2 kept | Phase 16 may be considered |
| 3 or more, or secondary 2 missed | Stop; analyse; change; new pilot |
| Fewer than 120 finish | No statement on safety; report why |
| No event at all | **Not** proof of safety: in 150 people an event that strikes 1 in 100 is missed in about 22% of pilots |

Success opens nothing by itself. Every release gate is still decided separately.

## 7. Changes, reporting, data

* A change of the software during a step ends the step. Urgent safety repair: allowed only to *add* protection, with the officer's and the ethics committee's decision.
* Reporting by DECIDE-AI; protocol by the relevant items of SPIRIT-AI. All results are published, also bad ones.
* Analysis: [statistical plan](STATISTICAL_PLAN.md). Safety: [safety plan](SAFETY_PLAN.md). Running it: [operations manual](OPERATIONS_MANUAL.md).
