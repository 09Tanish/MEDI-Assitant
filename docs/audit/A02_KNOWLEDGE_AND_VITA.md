# A02: Medical knowledge, retrieval and VITA

Baseline `f43e736`, 2026-12-23. Written by the agent that also built the system. Details, root causes and acceptance criteria of each finding: [FINDINGS.md](FINDINGS.md).

The A02 specification was not received. The scope is derived from the master authorization.

## Verdict

VITA is careful but not yet useful. It refuses unsafe questions and quotes real sources. In the release configuration it gives a
direct answer to about one basic question in three. The original chat has the opposite problem: it always answers, from content
that no clinician has reviewed.

## Experiment: 20 basic questions

| | Release image (hashing) | Semantic model |
|---|---|---|
| Direct answer | **7 of 20** (18–57%) | **14 of 20** (48–85%) |
| Partial | 7 | 4 |
| Does not answer | 4 | 1 |
| Wrong condition | 1 (tuberculosis answered with blood clots) | 0 |
| Said it could not answer | 1 (dengue) | 1 |

The ranges are 95% intervals. The auditing agent graded the answers, so treat the figures as a first look. Answers:
`results/readability.json`, grades: `results/relevance_grades.json`. The questions were not frozen in a separate commit first.

## Findings

| ID | Priority | Finding | Effort |
|---|---|---|---|
| 02-001 | P1 (blocks release) | VITA answers many basic questions badly in the release configuration, and once about the wrong disease | L |
| 02-002 | P1 (blocks release) | No medical source has been reviewed by a clinician, so production knowledge answers are empty | XL |
| 02-003 | P1 (blocks release) | The original chat gives medical content in production although its own release status is "not eligible" | M |
| 02-004 | P1 (blocks release) | Knowledge answers can tell people in India to call 9-1-1 | S |
| 02-006 | P1 (blocks release) | Published scores measure support in a source, not usefulness, and the developer wrote every question set | L |
| 02-005 | P2 | The original chat misses the refusal for some questions about taking, starting or skipping medicine | S |
| 02-008 | P2 | Hindi and Telugu users get safety messages at best, never an answer | XL |
| 02-007 | S | VITA refuses unsafe requests and retrieval holds in the release configuration | – |

## Existing records that stay open

W01 (coverage 43.0%), W03 (guideline conflicts), W04 (Hit@4 93.0%, target 96.5%), W05, W24 and W25. The audit changes none of them.
