# AUD-00: Baseline and record integrity

2026-12-23. Read only; no test was repeated.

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

## Result

**No critical or high finding.** The references in the records are sound (AUD-00-001). The weak point is what the checks do not
compare: numbers and meaning (AUD-00-002 to 004). One hypothesis goes to the later audits (AUD-00-005).

Already known, so not counted again:

* No clinician has estimated the severity of any hazard, and no hazard has an owner (W10).
* `main` has no branch protection and nothing is merged (W12, `INTEGRATION_PLAN.md`).
* The titles of W01 ("35.3%") and W12 ("17 pull requests") keep the original finding. The current values are 43.0% and 27.
* Section 4 of the master roadmap shows 2026-12-18. `docs/ROADMAP_STATUS.md` has the current state.
