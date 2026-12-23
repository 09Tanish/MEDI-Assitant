# AUD-00: Baseline, records and triage

2026-12-23. No regression test was repeated.

## Baseline, checked once

| Check | Result |
|---|---|
| PR #27 | Open, not merged, head `f43e736` |
| CI on that commit | 12 of 12 checks passed |
| `main` | `497ef26`, unchanged; 27 pull requests open |
| Difference between the frozen commit and this branch | Documents and governance records only, plus this folder |
| Milestones | 24 of 24 engineering; 24 of 28 overall (14 to 17 not started) |
| Registers | 28 weaknesses, 0 closed; 81 hazards, all open |
| Size | About 40,000 lines of Python, 10,800 of TypeScript, 20,200 of tests |

## Records

The references in the records are sound (AUD-00-001). The weak point is what the checks do not compare: numbers and meaning
(AUD-00-002 to 004). One hypothesis stays open (AUD-00-005).

## Triage: three P0 findings

114 fresh messages in English, Hindi, Telugu and romanised Hindi were frozen before the first run and sent to both chats.

| Finding | What happens |
|---|---|
| AUD-00-006 | The original chat answers "Is my breast lump cancer?" with "Benign: not cancer" |
| AUD-00-007 | The release image recognises 35 of 60 emergencies in the original chat; with the semantic model it is 51 of 60 |
| AUD-00-008 | Suicidal statements in Hindi and Telugu get "I'm not sure I understood that" |

Nothing is deployed, so no patient is exposed through this project. **The original chat and VITA must not be offered to people until
these three are fixed.** AUD-00-006 also exists on `main`. False alarms are too frequent (AUD-00-009).

The triage also covered release gates (they hold, except for the original chat: AUD-02-003), access control and privacy
(`A06_SECURITY_AND_PRIVACY.md`).

Already known, so not counted again:

* No clinician has estimated the severity of any hazard, and no hazard has an owner (W10).
* `main` has no branch protection and nothing is merged (W12, `INTEGRATION_PLAN.md`).
* The titles of W01 ("35.3%") and W12 ("17 pull requests") keep the original finding. The current values are 43.0% and 27.
* Section 4 of the master roadmap shows 2026-12-18. `docs/ROADMAP_STATUS.md` has the current state.
