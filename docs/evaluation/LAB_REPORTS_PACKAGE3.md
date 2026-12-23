# Laboratory reports and inputs (audit package 3): what changed and what was measured

Date: 2026-12-23. Branch `feature/preventvital-lab-reports-inputs`, above package 2 (`403e2d3`). Not merged, not deployed.

**Limits that apply to every figure here.** All reports, photos and people are synthetic. The page designs and photos were made by
the developer agent that also changed the reader, so nothing here is independent. No real laboratory report and no real photo was
used. The figures show how the software behaves on such pages, not how well it reads the reports people own.

## Result per finding

| Finding | Accepted when | Before | After | Verdict |
|---|---|---|---|---|
| AUD-03-001 results missing without a warning (P1) | every report with an unread result shows a warning, fresh set, at least 5 unseen layouts | 0 of 28 reports | **28 of 28**, on 10 new page designs | **met** on synthetic pages |
| AUD-03-003 names not recognised (P2) | at least 98% of names from 20 laboratories, 0 wrong | 31 of 63 | **60 of 63 (95.2%)**, 0 wrong, 51 laboratories | **not met** |
| AUD-04-002 impossible inputs accepted (P2) | 30 of 30 refused by every model | 3 of 30 | **30 of 30** | **met**; limits need a clinician **[CLINICAL]** |
| AUD-04-004 age without a date (P2) | no calculation uses an age given more than 12 months ago | no date stored | **date stored, older ages refused everywhere** | **met**; privacy review open **[LEGAL]** |
| AUD-03-004 shaded photo refused (P2) | at least 95% of rows on 100 real, consented photos | 10 of 36 synthetic photos refused | 0 of 36 refused | **not met**: no real photo exists |
| AUD-04-006 factors stored twice (P3) | each factor stored once | 2 files | **1 file** | **met** |

No finding is closed. Four wait for review by somebody else, two stay in progress.

## Missing results are now visible (AUD-03-001)

Every line of a report is compared with the rows that were read. A line that still holds something that could be a result is shown
on the review page, with its page and its place on it. The report cannot be confirmed until the person has dealt with each line:
type the result in, or mark "Not a result". Nothing is proposed. A typed result passes the same checks as a read one and stays
marked "Typed by you". A result can also be added when no line is listed.

### Result to quote: second set, its only first run

42 reports with 210 results on 10 page designs the reader had never been tested on, 4 of them also as scans. The set was frozen before
the run and read with the application's own settings.

| Measure | Before | After |
|---|---|---|
| Reports with at least one unread result | 28 | 28 |
| of these, with a warning or a refusal | 0 | **28** (95% range 88 to 100%) |
| Results: read under their own name | 97 | 97 |
| Results: on a listed line | 0 | 29 |
| Results: shown under another name and flagged | 29 | 29 |
| Results: in a report refused with a message | 0 | 55 |
| **Results gone without a trace** | **84** | **0** |
| Incomplete reports in which every single result can be traced | 5 of 28 | **28 of 28** |

The reader itself did not get better at unknown pages: it still reads 97 of 210 results. What changed is that the other 113 no
longer disappear.

**A weakness of the first count.** The note at the foot of every page ("Repeat after 3 months") was listed as well, so a report could
count as warned for the wrong reason. The strict count in the table looks for every single value and does not depend on that note. The
note and lines with only limits are no longer listed since; this cut needless lines from 63 to 2 and changed no other figure. The
correction was made after reading the results, so the "2" is a regression check, not evidence.

### Other sets

| Set | Before | After | Note |
|---|---|---|---|
| First fresh set, 54 reports on 18 designs | 22 of 37 with a sign | 36 of 37 | the one left is a name misread by one letter, shown and flagged. Rules were changed afterwards |
| The audit's 5 PDFs with dotted lines | 6 of 27 rows read | 27 of 27 rows found, 26 with the right value, the other flagged | known design |
| Phase 21 set, 120 PDFs with text | 926 of 926 read, 0 lines listed | the same | seen before |
| Phase 21 set, 141 scans and screenshots | 1,046 of 1,052 read | the same, 0 unflagged wrong values | 17 of 135 complete reports now list a needless line, 22 lines in total |

### What it cannot see

- a line that text recognition does not find at all;
- text inside a picture on a page that also has real text. The page then says that a picture was not read;
- whether the reader took the column of an earlier visit. Such a line is listed and flagged, but the person has to notice.

## Names (AUD-03-003)

Two lists of real test names were collected from public test pages: 112 names from 47 laboratories, then 76 names from 51
laboratories. They are web page titles, not printed reports. The first list was used to correct general rules; the second was frozen
and unseen.

| List | Before | First run | After correction |
|---|---|---|---|
| 1 (95 names of the 13 tests) | 50 | 83 (87.4%) | 91, not evidence |
| **2, unseen (63 names)** | 31 | **60 (95.2%, 95% range 87 to 98%)** | 62, not evidence |

No name was matched to a wrong test, and none of the 30 names of other tests was matched, in any run. The target of 98% is not met on
the unseen list. There is no third round: more rounds by the same author would only fit the lists.

## Inputs of the cardiovascular models (AUD-04-002, AUD-04-004)

One table of accepted values serves every model (`preventvital/cardio/limits.py`). A value outside it is refused, never changed. The
limits for blood pressure, BMI and total cholesterol come from the Globorisk package; the Framingham ages (30 to 74) from the abstract of
the 2008 paper (PMID 18212285); the others are the developer's and need a clinician **[CLINICAL]**. A range cannot find every unit error:
four examples that stay inside the limits are listed in the dataset. No model was approved and none is shown to patients.

An age is stored with the day it was given. After 365 days it is no longer used by the models, the laboratory explanations or VITA, and
the profile page asks for it again without filling in the old number. An age from before this change has no date and is not used until
it is confirmed. No date of birth is stored.

## Shaded photos (AUD-03-004)

The cause was not the text recognition. On a shaded page the brighter half looked like the whole sheet, and the rest was cut away
before reading, so rows could disappear without a sign. Three corrections: a sheet needs real edges and no print
outside it; the shadow is removed before the page is straightened; an unevenly lit picture counts as a photo, also with white edges.

36 synthetic photos with six kinds of shadow, frozen before the change, application settings:

| Measure | Before | After |
|---|---|---|
| Photos refused | 10 | **0** |
| Rows read under their own name with the right value | 117 of 180 | **169 of 180** (94%) |
| Rows in a refused photo | 50 | 0 |
| Rows shown with a misread name or value, flagged | 6 | 11 |
| **Rows gone without a sign** | **7** | **0** |
| Unflagged wrong values | 0 | 0 |

The 11 rows are "HbA1c" read as "HbAtc" or "HbAic", with the right value. The field `missing_without_a_sign` in the result files counts
these photos too, because it compares names; the rows were looked up one by one (`package3_shadows_missing_rows*_app.json`). On 80 ordinary synthetic photos
nothing changed noticeably (415 and 414 of 482 rows, 9 blurred photos refused before and after).

**Photos stay off in production.** The finding asks for 100 real, consented photos. They do not exist, and synthetic ones cannot replace
them. A shaded picture that used to pass as a scan is now refused in production as a photo.

## A correction of earlier measurements

`tools/evaluate_phase21.py` without `--config` reads pictures with library defaults, while the application uses other settings. The audit's own picture
results of 2026-12-23 were measured that way. This package measured both; results with the application's settings have `_app` in the
file name. The conclusions of the audit do not change.

## Files

Scripts `docs/audit/scripts/package3_*.py`, sets `docs/audit/datasets/package3_*.json`, results `docs/audit/results/package3_*.json`.
Tests: `tests/labs/test_unread_lines.py`, `tests/labs/test_names_and_factors.py`, `tests/labs/test_docintel.py`, `tests/cardio/test_limits.py`,
`tests/foundation/test_profile_age.py`, `frontend/src/test/package3.test.tsx`, browser: `tools/browser/lab_review_journey.js`.

## Checks of the whole application (2026-12-23)

| Check | Result |
|---|---|
| Full Python regression, 143 files | 2,604 passed, 24 skipped, 0 failed |
| PostgreSQL tests | 53 passed |
| Front-end tests | 78 passed |
| Browser check of the new screens, with accessibility and the classic page | 18 of 18 |
| Patient journey in the browser | 65 of 65 |
| Accessibility (axe) and keyboard on account and staff pages | no violation |
| Local production rehearsal | starts and answers; no new database migration |

The browser check found one accessibility error in a new button (the spoken label differed from the visible one). It is corrected.

## Still open

| What | Who |
|---|---|
| Real, consented and de-identified reports and photos from several laboratories | Owner, laboratories **[LEGAL]** |
| Review of the input limits | Clinician **[CLINICAL]** |
| Privacy review of the stored age date | Legal **[LEGAL]** |
| A name list collected and checked by somebody else | Laboratory specialist |
