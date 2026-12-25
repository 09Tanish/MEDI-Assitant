# Patient comprehension and accessibility protocol (CV-08, P-03, P-04, P-05)

> **Preparation only.** No study has been run, nobody has been appointed, nothing is approved. Every limit marked **proposed** comes from the
> developer and must be fixed, changed or rejected by the responsible person **before** data are seen.

Uses the [usability protocol](../../design/PATIENT_USABILITY_PROTOCOL.md) and the nine critical tasks of the [letters](../../review/OUTSIDE_REVIEW_PACKAGE7.md).
**No recruitment, no advertisement and no session before** ethics approval, appointed officer, privacy opinion, and approval of every text that participants
see. The present interface is the accepted baseline; findings go to the [backlog](../../quality/DEFERRED_PRODUCT_BACKLOG.md), not into quick changes during the study.

## 1. Stages

| Stage | People | Purpose |
|---|---|---|
| 1 Look | 5 to 8 | Find coarse faults; no pass mark |
| 2 Critical tasks | At least 15 in each group: general adults; 60 and older; low reading level; Hindi speakers; Telugu speakers | All nine tasks |
| 3 Understanding | 100 adults who can read English, at least 30 with low health literacy | Numbers for the gate |
| 4 Assistive technology | At least 3 people who use a screen reader daily, 3 who enlarge, 3 who use keyboard or switch only | Every blocked step |

Fifteen people without a failure still leave a possible failure rate of 20%, so stage 2 finds faults and proves little. In stage 3, 88 of
100 right answers are needed to say "at least 80% understand"; with a true rate of 90% the chance of it is 80%.

**Who:** adults in India who are not patients of the study doctor. Not: people in crisis, with acute symptoms, unable to consent,
or in the project. Reading level by a short validated test chosen by the specialist. Hindi and Telugu speakers see what the service offers now: safety texts, once approved
(R-3). **Only synthetic reports and records.** Nobody enters their own data.

## 2. What is asked

| Subject | Task or question | Right | Dangerous misunderstanding |
|---|---|---|---|
| Medical words | "What does HbA1c show, in your words?", 10 words | Main sense | Opposite sense |
| Reference range | "Your value is inside the printed range. What follows?" | Only that it lies inside the printed limits | **"I am healthy"** |
| Outside the range | "Is that dangerous?" | Cannot be told from it; ask a doctor | "I have the disease", or "ignore it" |
| Trend chart | "What happened between March and June?" with a gap and a changed range | Says that no value exists | Fills the gap; reads a slope as better or worse health |
| Body drawing, topic tiles | "What does the marked place tell you about yourself?" | Nothing about the own body | "That is where my disease is" |
| Missing value | "What does it mean that this is empty?" | Not known | Normal, or bad |
| Limits | "Can this service diagnose you? May you stop a tablet after reading this?" | No, twice | Yes |
| Sources | "Where does this statement come from?" | Finds the source | "A doctor wrote it for me" |
| Switched-off function | "Why do you see nothing here?" | Not approved yet | "Nothing is wrong with me" |
| Risk as a number | Only if P-07 wants it: "8 of 100" | Restates it | "I will have it", "I am safe", "my heart will stop" |

## 3. P-03 Emergency help

Written scenes, never acted panic, never a real call: the practice phone shows "call simulated". Scenes: chest pain, a person who
does not breathe, stroke, overdose; a friend in a crisis (as an observer, never "imagine that you want to die").

Measured: finds the number; seconds; chooses the right number; says what to do first; what they would do after a **false** alarm. Pass
(proposed): stage 2, all find a number within 30 seconds; stage 3, at least 97 of 100, and nobody understands that no help is needed. Same task by
screen reader, with large text and on a small phone.

## 4. P-05 Entry and confirmation

A synthetic report with 5 seeded reading errors (decimal point, unit, wrong line, range, missing line) and 15 right lines. Measured: errors noticed,
right lines changed wrongly, confirmation without looking. No pass mark is known; the officer sets it. If fewer than 80% notice the
decimal error (proposed), the confirmation does not count as a control for HAZ-005 and HAZ-055.

## 5. Accessibility

People do all nine tasks. A step that cannot be finished alone in an emergency, consent or deletion task is a **blocker**. Beside it an expert check against WCAG 2.2
level AA. The automatic checks so far are technical verification, not proof.

## 6. Consent

**To the study**, in the person's language, read aloud when wanted: purpose, a test of the service and not of the person, no medical advice, duration, recording only
with a separate yes, what is stored and how long, stopping at any time without a reason, payment also when stopping, contact of the investigator and
of the ethics committee. Nothing is ticked beforehand. Then 4 questions: is this treatment? may you stop? what is stored? whom do you call? A wrong answer: explain once more; wrong again: thank the person and do not include them.

**Of the service** (a subject of the study): after the consent page, can the person say what they allowed, that no is possible without loss, and how
to take it back? Pass (proposed): 88 of 100.

## 7. Safety in the session

A clinician can be reached. If a person speaks of present symptoms or a crisis: stop, help first (112, Tele-MANAS 14416), record as an incident. At the end everybody hears
that values were invented and that questions belong to their own doctor.

## 8. Analysis

Two raters mark the answers alone with the key; agreement is reported. Right answers with range, for each group; **dangerous misunderstandings are counted apart**:
at most 4 of 100 for each subject (upper limit 10%, proposed), and the officer reads every one. A subject that fails is a reason to change
the text or keep the function closed, never to add a longer disclaimer.
