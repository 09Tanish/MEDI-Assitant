# A05: Patient experience and accessibility

Baseline `f43e736`, 2026-12-23. Written by the agent that also built the system. Details, root causes and acceptance criteria of each finding: [FINDINGS.md](FINDINGS.md).

The A05 specification was not received. The scope is derived from the master authorization.

## Verdict

The interface passes every automatic check, but no patient has used it. The words are harder than recommended for patients.

## Experiment: reading level of 20 English answers

| | Release image | Semantic model |
|---|---|---|
| Median school grade (Flesch-Kincaid) | 11.4 | 11.9 |
| Grade 8 or below | 5 of 20 | 3 of 20 |
| Above grade 12 | 8 of 20 | 9 of 20 |

A [review of 2,585 patient materials](https://pmc.ncbi.nlm.nih.gov/articles/PMC8205335) cites grade 6 as the American Medical
Association's recommendation; only 2.1% of those materials met it.

## Patient study needed before release

| Step | People | Question |
|---|---|---|
| Find problems | 5 to 8 | Where do people get stuck? |
| Confirm safety | At least 15 per group ([FDA guidance](https://www.fda.gov/downloads/medicaldevices/deviceregulationandguidance/guidancedocuments/UCM259760.pdf)) | Do they find 112, notice a warning, correct a value, understand consent? |

Groups: English readers, Hindi or Telugu speakers, people over 60, screen-reader users. It needs an ethics decision and a usability
specialist. Accept when every error in a safety-critical task has been analysed and solved.

## Findings

| ID | Priority | Finding | Effort |
|---|---|---|---|
| 05-001 | P1 (blocks release) | No patient has ever used the product in a study | XL |
| 05-002 | P2 | Knowledge answers are hard to read: median school grade 11.4 | L |
| 05-004 | P2 | No person who uses a screen reader has tried the application | M |
| 05-005 | P3 | VITA suggests personal questions that production always refuses | S |
| 05-003 | S | Automatic accessibility checks are clean across the application | – |

## Existing records that stay open

W05, W09 and W20.
