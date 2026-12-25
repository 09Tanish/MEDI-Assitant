# Medical content review: workflow and checklist (CV-03)

> **Preparation only.** No study has been run, nobody has been appointed, nothing is approved. Every limit marked **proposed** comes from the
> developer and must be fixed, changed or rejected by the responsible person **before** data are seen.

Uses the existing [review workflow](../EVIDENCE_REVIEW_WORKFLOW.md) and portal. State today: **0 of 1,163 documents, 0 of 78 entries, 0 of 95
illustrations approved**, so production shows none of them.

## 1. What there is, in the order of safety

| Tier | Content | Documents | Reviewers: always two or more (rule of the portal) |
|---|---|---:|---|
| 1 | Emergency, crisis, first aid, medicines | 120 | Both specialists of the subject (proposed) |
| 2 | Behind answers to basic questions, or shown by the original chat | 244 | One of them a specialist (proposed) |
| 3 | Subjects with limits, targets and risk figures | 453 | One of them a specialist (proposed) |
| 4 | Everything else | 346 | Any two of the committee's fields |
| | **All** | **1,163** | |

* These are 1,085 documents of the library and the 78 entries of the original chat. The **216 prioritized sources** lie in tiers 1 and 2.
  Their earlier order (which review completes most answers soonest) still helps inside tier 2: form `sources.csv`.
* The tiers follow the subject and words in the title. They are an order of work and can be wrong; reviewers report misplaced documents.
* Beside them: 50 symptom words, 8 cardiac arrest steps, 95 illustrations (24 near emergency subjects, 15 of procedures), 73 safety texts to
  be translated to Hindi and Telugu, 6 conflicts between guidelines (W03).

**Smallest useful start:** the 78 entries, 50 symptom words, 8 steps and tier 1. Tiers 3 and 4 can stay closed for as long as wanted: a
document without approval is simply not used.

## 2. Workflow

1. The administrator puts a package in the portal: `flask --app app preventvital enqueue-review-package --name <package> --admin-email <admin>`.
2. Assignment by specialty; nobody reviews their own text.
3. Each reviewer opens the **original page**, not only the stored text, and works through the checklist.
4. Decision in the portal, tied to the checksum of the exact text. When both agree, a clinician sets the document to approved. The software does
   not check the first before the second ([gaps](REVIEWER_KIT.md#4-deciding)). A changed text loses its approval.
5. Approval ends after at most 365 days, earlier if the reviewer sets a date, and at once when revoked or when the source is retracted
   or replaced.
6. Release still needs every gate of the function. Approval of a source opens no gate.

## 3. Checklist for each document

**Stop at the first "no" among 1 to 5: the document is rejected or returned.**

| # | Question | yes / no |
|---|---|---|
| 1 | Is it the page of the organization named, and is the stored text the same as the page? | |
| 2 | Is it current: not replaced, withdrawn or retracted? | |
| 3 | Is it right, compared with a present guideline that you name? | |
| 4 | Can nothing in it cause harm when read without a doctor? | |
| 5 | Is a warning about urgent help present where it is needed? | |
| 6 | Is it suitable for adults in India: names of medicines, units, food, access to care, emergency number? | |
| 7 | Is the group it applies to clear (adults, pregnancy, children, kidney disease)? | |
| 8 | Do its numbers agree with other approved documents? If not, note the conflict; never choose silently | |
| 9 | Are medicines described without a dose or advice to start or stop? | |
| 10 | Would somebody without medical training understand it? | |
| 11 | When must it be read again? | date |

**More for special content**

| Content | Also check |
|---|---|
| First aid, cardiac arrest | Order of steps agrees with the current resuscitation guideline named by the reviewer; 112 comes first; no step needs training without saying so |
| Crisis | Reviewed by a mental-health specialist; no method is described; 112 and Tele-MANAS 14416 are present, and Tele-MANAS has confirmed in writing that number, hours and languages are right |
| Medicines | A pharmacologist or pharmacist; Indian names; interactions named are complete enough or the text says they are not |
| Original chat entries | `approve`, `correct` or `remove`; the paraphrase says no more than its source |
| Hindi, Telugu | Translated by one, translated back by another, read by at least 5 lay readers (proposed), clinician approves |
| Illustration | Right in anatomy and labels; colours unchanged; text for blind readers right; not to be mistaken for an instruction or for the person's own body |

## 4. Licence and origin

The licence reviewer confirms each **group**, then samples it: all documents of small groups, at least 30 of each larger one (proposed).

| Documents | Licence recorded | To confirm |
|---:|---|---|
| 888 | Public domain or free of copyright (MedlinePlus, NHLBI, NCI, CDC, NIDDK, NIMH) | Page has no material of others; credit is shown |
| 127 | CC BY, open-access articles | Version of the licence, authors named, changes marked |
| 51 | Reproduction with acknowledgement (48 ICMR, 3 NHM) | The website terms cover this use, also commercial use |
| 19 | Own summary, WHO text not copied | Summary is not a copy; no WHO endorsement implied |
| 78 | Original chat, paraphrased | Same, and the owner's right to the text (AUD-07-008) |
| 95 pictures | 90 CC BY 3.0, 3 CC BY-SA, 2 public domain | Credit shown; the share-alike pictures are handled apart |

Origin of each document: address, organization, publication date, checksum and import date are stored. A date that the source does not state is
shown as "not stated", never guessed.

## 5. Quality of the review itself

* 5% of the approved documents get a third, blind review (proposed). More than 1 in 20 of them with a serious error: all items of these two
  reviewers since the last sample are repeated.
* At most 25 documents a day for one person (proposed), because tired reviewers approve too easily (CAND-05).
* Agreement is reported with P-09.
