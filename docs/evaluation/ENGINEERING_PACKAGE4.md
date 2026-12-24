# Review, merge and engineering checks (audit package 4): what changed and what was measured

Date: 2026-12-24. Branch `feature/preventvital-engineering-checks`, above package 3 (`3067373`). Not merged, not deployed. No answer,
rule, threshold or release gate was changed.

## Result per finding

| Finding | Accepted when | Before | After | Verdict |
|---|---|---|---|---|
| AUD-01-003 unreviewed requests (P1) | 0 unreviewed; `main` needs a review and passing checks | 27, now 31; unprotected | the same; guide, order and settings prepared | **not met**: needs a reviewer and the owner |
| AUD-01-009 no style or type check (P2) | Ruff passes in CI, no function above 25, type check passes | none; 5 functions above 25 | both in CI; **0 above 25**; 339 old type findings recorded | **met**, with the old findings open |
| AUD-01-012 journey and long jobs (P2) | journey on each change, longest job at most 20 minutes | not in CI; 54.6 minutes | both journeys run on each change (66 and 21 checks); longest job 11.9 minutes (54.6 before) | **met** |
| AUD-00-002 copied counts (P2) | 0 differ, enforced | 2 | **0**, written from the registers | **met** |
| AUD-00-003 notes in the evaluation field (P2) | 0 | 27 | **0** | **met** |
| AUD-00-004 functions without a hazard (P2) | 0 | 2 | **0** | **met**; wording needs a clinician **[CLINICAL]** |
| AUD-00-005 open hazards without a reason (P3) | 0 | 56 | **0 of 83** | **met**; the engineer's reasons |
| AUD-07-005 release label (P3) | label, health page and tag agree in CI | not checked | label, image, health page and commit agree | **partly met**: no tag, the owner has not named a version |

No finding is closed.

## Review and merge (AUD-01-003)

`docs/quality/REVIEW_AND_MERGE_GUIDE.md` divides the final state into seven groups with reviewers' questions, gives the merge order and
explains the proposed settings (`governance/branch_protection_proposal.json`). They were not applied. Each of the 30 earlier branches
contains the one before it, so nothing conflicts.

## Style, complexity and types (AUD-01-009)

* Five functions above the limit were divided: the application factory, the register check, the message check, the answer function and
  the report reader. The rewritten report reader gave the same output as the old one on all 66 compared files.
* `ruff.toml` sets the rules. Layout rules that would rewrite most files are off until the merge.
* `tools/type_check.py` compares each file and kind of finding with `governance/type_findings.json` and fails when one is new. A crash of
  the checker also fails.

## CI (AUD-01-012)

* The evaluation read all 21,714 texts with the embedding model twice, 24 minutes each. Four parallel jobs now embed a quarter each,
  once, and both evaluations use the result. Before use the model embeds sample texts again and refuses a difference.
* **The questions are unchanged.** Compared with the last run of package 3, the four Phase 8B sets give identical figures. In the NCD
  evaluation a local run differed in one of 165 answers. The cause is not the shared vectors: all 21,715 agree with an index built the
  old way (largest difference 0.0000002). The vector search is approximate and misses part of the exact 20 best texts in about 7% of
  the questions (24 of 325; 23 in the old index). The two CI runs of the same package 3 commit already differed by this one answer; the
  better one equals the figures of this branch. No emergency question was missed in any run.
* The tests run in three parts of similar length. A test proves that each file is in exactly one part.
* The patient journey (66 checks) and the account journey (21 checks) run against the release image in production mode.
* `required` is green only when every job succeeded.

| Job | Before (minutes) | After (minutes) |
|---|---:|---:|
| style (new) | — | 1.3 |
| test, longest of 3 parts | 32.2 | 11.9 |
| frontend | 0.4 | 0.5 |
| security | 1.1 | 1.2 |
| container, now with both journeys | 2.9 | 4.8 |
| rag-eval | 2.9 | 2.4 |
| ncd-embeddings, longest of 4 parts (new) | — | 9.4 |
| ncd-eval | 54.6 | 8.5 |
| required (new) | — | 0.1 |

A whole run takes 18 minutes. Times are the longer of the two runs on the first complete commit of this branch, on GitHub's own machines.

## Safety file (AUD-00-002 to AUD-00-005)

* The formal evaluation and the engineer's note are separate fields. The register refuses an evaluation without a recorded basis, an
  open hazard without a reason, and a function behind release gates without a hazard of its own.
* New: HAZ-082 (wrong risk flag) and HAZ-083 (unsuitable program). Both functions are closed in production.
* The safety case had said 40 hazards and eight advisories; there are 83 and nine.

## Release identity (AUD-07-005)

The image and `/api/ready` name the commit. CI compares the label, the page, the commit and any tag on it.

## Open

* A human review of all 31 requests, and the protection of `main` (owner).
* The name of the release (owner).
* 339 type findings; formatting after the merge.
* Clinical review of the hazards and a residual-risk evaluation **[CLINICAL]**.
