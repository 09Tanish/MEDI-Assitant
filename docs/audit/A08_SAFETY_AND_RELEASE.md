# A08: Clinical safety, governance and release readiness

Baseline `f43e736`, 2026-12-23. Written by the agent that also built the system. Details, root causes and acceptance criteria of each finding: [FINDINGS.md](FINDINGS.md).

The A08 specification was not received. The scope is derived from the master authorization.

## Verdict

**Not ready for patients.** The gates do their job, and the records are honest about missing approval. They are too positive about
emergency detection, and the original chat stands outside the gates.

## Emergency recognition: recorded and fresh

| Set | Configuration | Emergency response |
|---|---|---|
| Two frozen sets (Phase 9B, reused since) | Phrase patterns, default test settings | 1.000 |
| Phase 19 hold-out (reused) | Release image | 28 of 28 |
| **Fresh audit messages** | Semantic model | **51 of 60** (74–92%) |
| **Fresh audit messages** | **Release image** | **35 of 60** chat (46–70%), **36 of 60** VITA |

The fresh set was frozen before its first run. The same agent wrote it, so a clinician's set may give other figures.

## Release readiness

| Area | Ready? | What is missing |
|---|---|---|
| Emergency guidance | No | Three P0 findings |
| Original chat | No | P0 findings, clinical review of its content (since package 1 production withholds that content) |
| Knowledge answers | No | Answer quality, reviewed sources |
| Lab report reading | No | Missing-result warning, real reports |
| Score, risk, programs, cardiovascular | No | Clinical owner, approval, validation |
| Accounts | No | Reset, limits, second factor for staff |
| Operations | No | Host, load target, people on duty |
| Legal | No | Device classification, privacy, PDF library licence |

## Findings

| ID | Priority | Finding | Effort |
|---|---|---|---|
| 08-001 | P1 (blocks release) | No verified clinician takes part, so all 81 hazards are open and unscored | XL |
| 08-002 | P1 (blocks release) | Emergency figures in the records are far better than on fresh wording | S |
| 08-003 | P1 (blocks release) | India's final guidance on medical device software (July 2026) is not reflected in the regulatory record | M |
| 08-005 | P2 | No evaluation set measures how a person in crisis is treated over several messages | M |
| 08-004 | S | The clinical release gates hold in production mode | – |

## Existing records that stay open

All 28 weaknesses and all 81 hazards. No clinical severity was assigned in this audit.
