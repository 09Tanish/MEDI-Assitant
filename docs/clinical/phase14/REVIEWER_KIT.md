# Reviewer recruitment and onboarding kit (CV-01)

> **Preparation only.** No study has been run, nobody has been appointed, nothing is approved. Every limit marked **proposed** comes from the
> developer and must be fixed, changed or rejected by the responsible person **before** data are seen.

Builds on the [committee proposal](../CLINICAL_REVIEW_COMMITTEE.md) and the [letters of package 7](../../review/OUTSIDE_REVIEW_PACKAGE7.md),
now 14 roles. **No name appears here, and none may be added before the person has agreed in writing.** Names and signed forms stay out of
this public repository.

## 1. Clinical safety officer

**Who:** a registered medical practitioner, trained in patient safety or clinical risk, not a developer and not paid by results.

| Does | Does not |
|---|---|
| Owns the hazard register, sets the scale for severity and probability | Write software or content and then approve it |
| Judges every hazard and what risk remains | Decide on law or data protection |
| Chairs the committee, decides the gate `safety_assessment` | Decide `authorization`: that is a different person |
| Can stop a study or withdraw a release alone, at once | Be overruled by the owner on a stop for safety |
| Confirms the limits of emergency and crisis studies before they begin | Move limits after seeing results |

The last line on the left needs the owner's written consent at appointment. A **deputy** is needed for absences.

## 2. Committee

| Seat | Votes on | Least qualification (proposed) |
|---|---|---|
| Clinical safety officer, chair | All | Section 1 |
| Emergency physician | Emergency, first aid, cardiac arrest | Specialist registration |
| Psychiatrist or clinical psychologist | Crisis | Registration, experience in suicide prevention |
| General physician | Conditions, original chat | Registration, MD or equal |
| Cardiologist | Heart content, risk models | Specialist registration |
| Laboratory physician or clinical biochemist | Laboratory | Registration, laboratory practice |
| Pharmacologist or clinical pharmacist | Medicine texts and refusals | Registration |
| Hindi and Telugu clinicians, one each | Their language | Native speaker and health professional |
| Biostatistician or epidemiologist | Study design, limits | Degree, experience with validation studies |
| Lay member | Comprehension, burden | None; no health profession |
| Privacy lead, ethics contact | Advice, no vote | Professional |

**Quorum (proposed):** chair or deputy, one specialist of the subject, the statistician for study matters, the lay member for texts and
studies with people. One person may hold two seats, but not both votes on the same item.

## 3. Finding and checking a reviewer

1. The owner sends the letter for the role. No answer counts as no.
2. The person sends name, registration number and register, qualification, and form A below.
3. An administrator checks the registration with the public register of the National Medical Commission, the state council or the body
   of the profession, and records date and reference. The software refuses this record when it comes from the reviewer's own account.
4. The credential gets a scope (kinds of items) and an end date. It can be revoked.
5. Account with the role clinician and a second factor. The role cannot be chosen at registration.
6. Onboarding, about 90 minutes: purpose and limits of the service, the scale, the portal, 5 practice items without effect, who to call.
7. Calibration: 30 shared items, rated alone, then discussed (P-09). Real decisions begin after it.

### Form A: conflict of interest (each year, and before each package)

| Question | Answer |
|---|---|
| Did you write, translate or program any part of what you will review? | |
| In the last 3 years: pay, shares, grants, gifts or travel from the project, its owner or a company with an interest? | |
| Do you or a close relative work for a laboratory, maker of a medicine or device, or author of a source under review? | |
| Are you the superior, employee, relative or treating doctor of anybody in the project? | |
| Are you paid for this review? By whom? Does the pay depend on the result? | |
| Anything else that a patient would want to know? | |
| Signature and date | |

Each "yes" goes to the chair (for the chair: to the lay member and the statistician). Outcome: no effect, barred from named items, or not
appointed. The portal refuses a decision by somebody who declares a conflict or who wrote the item. Fixed pay for time is acceptable; pay for approvals is not.

## 4. Deciding

```text
item with exact text and checksum
  -> two reviewers or more, each alone (the portal accepts no fewer)
       both approve ................. approved for this text, at most 365 days
       one or both want a change .... revision required -> new text = new item -> again from the start
       both reject .................. rejected, stays withheld
       they disagree ................ talk once, reasons recorded -> third reviewer decides, in the minutes
                                      -> as a new item, or no decision = withheld
  -> gate decision by another person -> release only if every gate of the function is open
```

* **Required for approval:** exact text or version, source, reasons in words, reviewer's name and number, date, conflict form.
* **No decision is a no.** Silence, expiry and doubt keep the text withheld.
* **Withdrawal:** any committee member can ask, the officer decides the same day; the text disappears from production at once.
* **Evidence accepted:** current guideline of an Indian or international public body; systematic review; for a claim about this software, a
  result under the [master protocol](MASTER_PROTOCOL.md). Not accepted: developer's tests as clinical evidence, output of a language
  model, a disclaimer in place of a control.

**What the software does not enforce yet** (found while writing this; nothing was changed):

| Gap | Until it is decided | 
|---|---|
| A document is set to "approved" by **one** signed-in clinician. The software does not ask whether the portal shows two agreeing reviewers | The officer compares both lists before any release; sample of 100% for tier 1 |
| After a disagreement the portal keeps "needs settling", also when a third reviewer decides | The decision goes into the minutes, and the item is entered anew |
| An approval may have no written reason | Returned by the chair |

## 5. Judging the hazards

1. The officer fills in `scale.csv` first: what 1 to 5 mean and which result is unacceptable. The project proposes none.
2. The officer and a second clinician fill in `hazards.csv` **alone**, 20 to 30 hazards a sitting, emergency functions first.
3. Compare; differences of 2 or more steps are discussed. Both first marks are kept.
4. `hazard_candidates.csv`: seven possible new hazards. "Yes" adds it to the register through change control.
5. A hazard with "not acceptable" keeps its function closed. "Cannot judge without study P-.." is a valid answer.

To read rather than fill in: [HAZARD_ASSESSMENT.md](HAZARD_ASSESSMENT.md).

## 6. When something is wrong

| Case | Tell | Within (proposed) | Decides |
|---|---|---|---|
| Person may be in danger | 112, or Tele-MANAS 14416; then the officer | At once | Officer |
| Red finding in a study | Officer and owner | Same day, at most 24 hours | Officer |
| Personal data seen by the wrong person | Privacy lead and owner | At once; legal deadlines by the lawyer | Privacy lead |
| Wrong text already approved | Officer | Same day | Officer withdraws |
| Pressure to approve | Lay member or chair | – | Recorded in the minutes |
| Disagreement of officer and owner about a release | Committee | Next meeting | Stays closed until the officer agrees |

Each decision has **one** accountable person: content, the reviewers; hazards, the officer; a study, its principal investigator; privacy, the
privacy lead; release, the owner. The developer is accountable for the software and decides nothing in this list. See also
[incident response](../../safety/INCIDENT_RESPONSE.md).

## 7. The folder a reviewer receives

```bash
python tools/review_kit.py make --out ../outside-review
```

```bash
python tools/review_kit.py check ../outside-review/clinical_safety
```

The first command writes 14 folders with letter and forms; the second says what is missing in a returned folder. Neither approves anything.
