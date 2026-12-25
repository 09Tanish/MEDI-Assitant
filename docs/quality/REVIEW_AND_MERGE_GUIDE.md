# Review and merge guide (audit package 4, AUD-01-003)

**All 35 pull requests, trial merge and rollback (2026-12-25): [INTEGRATION_PLAN.md](INTEGRATION_PLAN.md), section 13, and
[FINAL_INTEGRATION_READINESS.md](FINAL_INTEGRATION_READINESS.md).** The text below is the state of its date.

State on 2026-12-24: 34 pull requests are open, each built on the one before. **No person has reviewed any of them.** `main` is not
protected. This guide prepares the work; it does not replace it. Neither a review nor a merge has taken place.

## Who

A senior engineer who did not write the code. For the groups marked [CLINICAL], a qualified clinician reviews the medical wording and
rules as well. An automated review by the system that wrote the code does not count.

## How to review: by subsystem, on the last branch

Reading 34 differences in order means reading code that later requests replaced. Review the final state in the groups below, on the
branch of the last request, and record every finding with file and line. Lines are source lines of the final state without medical
content, evaluation data and the built front end.

| Order | Group | Folders | Lines | Look for |
|---:|---|---|---:|---|
| 1 | Accounts, consent, privacy, base | `app.py`, `preventvital/accounts`, `core`, `consent`, `privacy`, `api`, `chatmemory`, `operations`, the files directly in `preventvital`, `migrations` | 8,666 | Access to another person's data, sessions, second factor, deletion, keys |
| 2 | Emergency and refusal [CLINICAL] | `preventvital/knowledge/safety.py`, `emergency*.py`, `answer.py`, `chatbot` | part of 14,760 | A missed emergency, a wrong refusal, order of the checks |
| 3 | Release gates and clinical rules [CLINICAL] | `preventvital/assurance`, `clinical`, `interpretation`, `risk`, `programs`, `score`, `cardio` | 9,875 | A way around an approval, a missing value read as normal |
| 4 | Laboratory reports and data quality | `preventvital/labs`, `dataquality`, `measures` | 7,892 | A changed or invented value, a skipped confirmation |
| 5 | Knowledge and answers [CLINICAL] | rest of `preventvital/knowledge` | with group 2 | Retracted or unreviewed sources in an answer |
| 6 | VITA, health data, patient pages | `preventvital/vita`, `health`, `experience`, `frontend`, `static`, `templates` | 19,791 | Judging words, personal data in logs, accessibility |
| 7 | Operation | `.github`, `Dockerfile`, `deploy`, `tools`, `render.yaml` | 17,403 | Secrets, unpinned actions, a check that cannot fail |

Start each group with its tests (`tests/<folder>`) and its hazards in `docs/safety/HAZARD_REGISTER.md`.

## A finding in an earlier request

Correct it on a new branch on top of the last request, with a test. Do not change an earlier branch: every later one would have to be
rebuilt, and the results recorded for its commits would no longer apply. `feature/preventvital-phase25-final-integration` stays at
`f43e736`.

## Protect `main` first (owner)

The proposed settings are in `governance/branch_protection_proposal.json`: one approval by another person than the last author, the check
`required`, no exception for administrators, no force push. `required` is green only when every CI job succeeded. It exists from
package 4 on. The first merge must therefore bring the workflow of the last request with it (see below), or the setting blocks it.

**Two people are needed.** GitHub does not let the author approve their own request. With one person on the project the settings would
stop every merge.

## Merge order

All 30 earlier branches contain the complete branch before them (checked with `git merge-base --is-ancestor`), and `main` has not
changed since the start. There is nothing to conflict. Two ways:

1. **One merge (suggested).** Change the base of the last request to `main` and merge it with a merge commit after all groups are
   approved. GitHub marks only requests with the base `main` as merged; close the others by hand
   (corrected 2026-12-25). The approved state is exactly the tested state.
2. **One by one**, 1 to 31, always with a merge commit. A squash merge breaks the stack. The states in between were tested once by the
   CI of their time and are not releases.

After the merge: run Ruff's formatter once in a request of its own, remove the layout exceptions from `ruff.toml`, delete merged branches,
and check that the weekly checks run (`.github/workflows/scheduled-checks.yml` works only on `main`).

## What a merge does not mean

It is no release and no clinical approval. The release gates stay closed, and both assistants stay restricted from patient use.
