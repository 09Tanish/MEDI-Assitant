# A04: Clinical methods and calculations

Baseline `f43e736`, 2026-12-23. Written by the agent that also built the system. Details, root causes and acceptance criteria of each finding: [FINDINGS.md](FINDINGS.md).

The A04 specification was not received. The scope is derived from the master authorization.

## Verdict

The mathematics is right and the features are closed, which is the correct state. None may open without a clinical owner. The first
question for that owner is whether Vital Score, risk rules, programs and cardiovascular estimates are all needed.

## Experiment: behaviour of the equations

| Check | Result |
|---|---|
| Published example, 2013 equations | 2.1, 3.0, 5.4, 6.1% against 2.1, 3.0, 5.3, 6.1% |
| Lower risk when one risk factor gets worse, 2013 equations | 756 of 16,416 comparisons |
| The same, Framingham | 0 of 1,296 |
| The same, India model | 61 of 1,260 |
| Impossible inputs | India model refuses; the other two calculate |

## Findings

| ID | Priority | Finding | Effort |
|---|---|---|---|
| 04-005 | P1 (blocks release) | No score, rule, limit or risk model has clinical approval or validation in Indian patients | XL |
| 04-002 | P2 | Two of three cardiovascular equations accept impossible inputs | S |
| 04-003 | P2 | The published equations sometimes give a lower risk for an older person or a smoker | S |
| 04-004 | P2 | Age is stored as a number without a date and never grows | S |
| 04-006 | P3 | Conversion factors stand in two files with slightly different numbers | S |
| 04-001 | S | Calculators reproduce published examples, and personal estimates stay closed | – |

## Existing records that stay open

W10, W14, W15 and W16. There is no cardiac-arrest prediction by design, and that must stay so.
