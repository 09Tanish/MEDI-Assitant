# Final corrections after the post-optimization evaluation

2026-12-24. Pull request #35, `feature/preventvital-final-corrections`, stacked on #34 (`0dbb09f`). Authorized by the repository owner for PO-01 to
PO-05 and PO-07 (`governance/final_corrections_authorization_2026-12-24.json`). PO-06 is deferred: [PERFORMANCE_BACKLOG.md](PERFORMANCE_BACKLOG.md).

**These are engineering corrections, not a clinical approval.** No emergency rule, threshold, medical source or release gate was changed. The
three missed targets of package 5, all open audit findings, 28 weaknesses and 83 hazards stay as they are. PreventVital remains a research
prototype that is not ready for patients.

## Verification matrix

"Before" and "after" are the same browser checks on the old and the corrected code with the same synthetic data
(`tools/browser/corrections_check.js`, [results](final_corrections/browser_checks.json)). Some checks look for text that did not exist
before, so the "before" number is not a defect count.

| Defect | Cause | Correction | Evidence | Before | After |
|---|---|---|---|---|---|
| **PO-01** range band on the wrong side | The open side of a one-sided range was left to the chart library | The band runs from the exact limit to the edge of the chart; axis always contains every value and limit; dashed line when the limit itself is outside. The server compares each value with the range of its own report, for table, description and tooltip | Drawn pixels measured for 11 cases on 2 screen sizes; `frontend/src/test/rangeBand.test.tsx`; `tests/interpretation/test_api.py` | 72 of 204 | **204 of 204** |
| **PO-02** installation breaks the emergency model | No upper limits; model not mentioned | README installs `requirements.lock`; model download, checksum and test run documented; `tokenizers` limited; visible warning in terminal and on every page in development; the container refuses to start | [Clean installation](final_corrections/clean_install.json) by the README's own commands; `tests/knowledge/test_emergency_model_missing.py`; CI job `clean-install` | not installable as written | **8 of 8** |
| **PO-03** emergency answer opens at its end | VITA scrolled to the end of the page | VITA and MediBot show the reply from its start; focus is one Tab before "Call 112"; in MediBot the button is directly under the title | 3 screen sizes, both assistants, after a long conversation, keyboard, scrolling | 32 of 45 | **45 of 45** |
| **PO-04** privacy note unreadable | Text colour of the light page on the dark side bar | Own colour for the side bar | Contrast in 2 themes and 2 sizes, and an automatic accessibility check (axe) of the MediBot page | 1.24 to 1 | **at least 4.5 to 1**, 8 of 8 |
| **PO-05** counts hidden | Two-column tables had a fixed minimum width | They fit the width | 5 screen sizes, 2 themes, counts equal to the server's | 45 of 60 | **60 of 60** |
| **PO-07** outdated records | Texts written for one date | See below | text comparison, `tools/check_traceability.py`, register checks | outdated | corrected |

### PO-01: cases

| Case | Drawn |
|---|---|
| `< 130`, `<= 150` | from the bottom of the chart to the limit; dashed or solid line |
| `> 40`, `>= 30` | from the limit to the top |
| `4.0 - 5.6` | between the limits |
| Value equal to the limit | "Above" for `< 130`, "Within" for `<= 150`, "Below" for `> 40`, "Within" for `>= 30` |
| No printed range | no band, reason written |
| Range that needs sex or another condition (`Male: ...`) | no band, reason written |
| g/dL and g/L in one chart | values converted and drawn, no band, reason written; the table compares each value in its own unit |
| Different ranges on different reports | no band, reason written; the table compares each value with its own report |
| All values far above or below the range | range and values both on the chart |

Every chart with a comparison says: "A value inside a laboratory's printed range does not by itself mean good health."

### PO-02: missing and incompatible model

| State | Development | Production |
|---|---|---|
| Installed by the README | no warning; indirect emergency wording recognised | starts |
| Model file missing | warning in the terminal and on every page, before sign-in too; plain emergency phrases still work | container refuses to start; otherwise "not ready" |
| `tokenizers` 1.x installed | the same, and the log names the library | the same; the file check alone did not notice this before |

### PO-07: what changed and what did not

* Weakness titles W08 and W12, their status notes and W08's dependencies name the present state. `original_finding` and all statuses are unchanged.
* README: status, installation, number of sources (1,127 investigated, 1,086 acquired, all pending review), when unreviewed sources are used.
* 35 open pull requests in the roadmap status, limitations and integration plan. Older sections keep their dates and numbers.
* VITA says which sources the server really uses: unreviewed and labelled in development, none approved in production.
* The final evaluation, the audit and all benchmark records are unchanged.

## Pictures

Left before, right after, synthetic data.

| | |
|---|---|
| PO-01 | [range below 130](final_corrections/screenshots/po01-desktop-ldl_cholesterol.webp), [range above 40](final_corrections/screenshots/po01-desktop-hdl_cholesterol.webp), [phone](final_corrections/screenshots/po01-phone-ldl_cholesterol.webp) |
| PO-02 | [sign-in page](final_corrections/screenshots/po02-vita.webp), [MediBot](final_corrections/screenshots/po02-medibot.webp) |
| PO-03 | [VITA laptop](final_corrections/screenshots/po03-vita-laptop.webp), [VITA phone](final_corrections/screenshots/po03-vita-phone.webp), [MediBot](final_corrections/screenshots/po03-medibot-laptop.webp) |
| PO-04 | [light](final_corrections/screenshots/po04-light-desktop.webp), [dark](final_corrections/screenshots/po04-dark-desktop.webp) |
| PO-05 | [desktop](final_corrections/screenshots/po05-1366-light.webp), [phone](final_corrections/screenshots/po05-390-light.webp) |
| PO-07 | [VITA](final_corrections/screenshots/po07-vita.webp) |

The first version of the PO-02 warning was missing on the sign-in page, and the comparison column of the trend table was cut off. The checks
had passed; the pictures showed it. Both are corrected and now have a check.

## Regression

| Check | Result |
|---|---|
| Full test suite, 158 files in four parallel parts, 2026-12-24 | 2,882 passed, 24 skipped, **3 failed** |
| The 3 failures | 2: the API description did not have the new fields yet; it was rebuilt from the recorded answers. 1: a new check found a second place in the README that installed from `requirements.txt` (section on hosting); corrected |
| The failed files after the correction | all passed |
| First CI run of the pull request (`e338f81`) | one part failed twice: the rebuilt API description had become too narrow, because an answer with counters depends on the order of the tests. The old description was kept and only the new fields were added |
| Full suite again | 2,861 passed, 24 skipped, 20 failed or stopped because the test machine had no disk space left ("report could not be stored"). With free space the three files concerned passed completely (116 tests) |
| Interface tests, type check, build | 99 passed, no error |
| Ruff, Python type check, change control, traceability, module cycles | no new finding |
| CI | see the pull request; it runs the full suite again, also with PostgreSQL and the release image |

The 24 skipped tests need PostgreSQL or optional components; the numbers of the final evaluation (2,868 passed, 24 skipped) stay as they were.

## Limits

* All checks were written and run by the developer with synthetic data. No patient, clinician or accessibility expert was involved.
* The demonstration model file came from a local copy with the verified checksum; CI downloads it from the publisher.
* The browser checks use Chromium only. Installation is tested on Linux only.
* Demonstration instructions: [DEMONSTRATION.md](../DEMONSTRATION.md).
