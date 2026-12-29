# Integration plan for pull requests #1–#17 (W12)

**Status: AUTHORIZED WITH CONDITIONS (2026-12-18). No merge is authorized yet.** The repository owner approved this
plan with conditions (§9). Each integration stage needs its own separate authorization; this document merges nothing. Only the repository owner may merge pull requests. The plan satisfies the first part of weakness
W12 ("prepare an authorized integration plan before Phase 20") **only once the owner records an authorization**
(§9). The second part, final integration verification, belongs to Phase 25. The plan is part of Master Roadmap V3.1
(rule 12).

Prepared 2026-12-18 from the live repository state. Every fact in §1 was checked against GitHub and git on that
date.

## 1. Current state (verified)

* `main` is at `497ef26`, the original MediBot, and has not moved since PR #1 was opened.
* All 17 pull requests are open, none is a draft, and none is merged.
* The stack is **strictly linear**. Each PR's base is the previous PR's branch. Each PR head is an ancestor of the
  next, and `main` is an ancestor of PR #1's head. Merging bottom-up therefore produces **no merge conflicts**:
  every merge is a fast-forward of content.
* Database migrations form one chain, 0001 → 0014. Each PR adds at most two migrations, and every migration has a
  `downgrade()`.
* Original MediBot code is changed additively only. Across the whole stack, `app.py` and `chatbot/` show 153 lines
  added and 5 removed. The removals are a rewritten medication-pattern condition and wiring in `app.py`. No
  MediBot file is deleted, and anonymous chatbot access is preserved and tested.
* `main` has **no branch protection**.
* Repository settings: merge commits, squash and rebase merging are all allowed. Head branches are not deleted on
  merge.

| PR | Phase | Head | Commits | Migrations | CI at head |
|---|---|---|---|---|---|
| #1 | 0–1 Foundation | `4a2e4e4` | 4 | 0001, 0002 | 2/2 passed |
| #2 | 2 Lab intelligence | `58080a5` | 2 | 0003 | 2/2 passed |
| #3 | 3 Medical RAG | `5239c4f` | 1 | 0004 | 4/4 passed |
| #4 | 4 Lab interpretation | `2be8a8f` | 1 | 0005 | 4/4 passed |
| #5 | 5 Vital Score | `54b6470` | 3 | 0006 | 4/4 passed |
| #6 | 6 Risk engine | `5d494ce` | 3 | 0007 | 4/4 passed |
| #7 | 7 Preventive programs | `a1ac595` | 3 | 0008 | 4/4 passed |
| #8 | 8 NCD and cardiac knowledge | `3e40573` | 2 | 0009 | 6/6 passed |
| #9 | 8B Knowledge expansion | `c1c44bb` | 6 | — | 6/6 passed |
| #10 | 9 Health intelligence | `ea459c6` | 1 | 0010 | 6/6 passed |
| #11 | 9B Clinical validation | `dfb20b5` | 1 | 0011 | 8/8 passed |
| #12 | 10 Personalised VITA | `51181ea` | 4 | 0012 | **9/10: `test` failed** (known flaky test, fixed in #13) |
| #13 | 11 VITA tools | `c8b8624` | 2 | — | 10/10 passed |
| #14 | 12 UI/UX redesign | `75f72d1` | 1 | — | 10/10 passed |
| #15 | 13 Integration, R1 candidate | `121300a` | 6 | — | 12/12 passed |
| #16 | 18A Knowledge completion | `e122a59` | 5 | 0013 | 12/12 passed |
| #17 | 18B Evidence intelligence + V3.1 | `fb3b8e8` | 3 | 0014 | 12/12 passed |

## 2. Principles

1. **Nothing is merged without the owner's authorization**, given per stage (§4) in the PR or in this document.
2. **Bottom-up order only:** #1, #2, … #17. Never merge a later PR first.
3. **Merge method: "Create a merge commit"**. Do not squash or rebase. Both rewrite commits, so every later PR in
   the stack would then show duplicate commits and artificial conflicts. The commit hashes cited in the phase
   records, change control and the evaluation results must also stay valid.
4. **Retarget before merging.** Because head branches are not deleted on merge, GitHub will not retarget the next
   PR automatically. After each merge, change the next PR's base to `main`, then confirm that it shows only its own
   commits.
5. **Green CI on `main` after every merge** before the next merge.
6. **R1 first, then Phase 18.** Stages A–F integrate the R1 candidate (#1–#15). The R1 baseline decision (W11) is
   recorded against the resulting `main`. Phase 18 (#16, #17) is integrated only after that.
7. **No content changes during integration.** If a review requests a change, it is made on that PR's branch and
   flows up the stack by merging the branch upward, not by rewriting history. It is recorded in change control when
   it touches a tracked artifact.

## 3. Proposed review stages

Grouping the 17 PRs reduces the owner's review effort. Each stage ends with a checkpoint (§5).

| Stage | PRs | Theme | Review focus |
|---|---|---|---|
| A | #1–#4 | Foundation, labs, RAG, interpretation | Accounts, consent (not preselected), roles (no public clinician or admin registration), encryption, audit logging, original MediBot untouched and still anonymous |
| B | #5–#7 | Vital Score, risk engine, programs | Configurations are approval-gated; production rejects unapproved configurations |
| C | #8–#9 | Knowledge corpus | Licences and permission basis; large corpus and index data additions |
| D | #10–#11 | Health intelligence, assurance | Missing data never read as poor or normal health; release gates, registries, change control |
| E | #12–#14 | VITA, tools, UI | Context authorization, no raw reports to external AI services, model answers research-only |
| F | #15 | Integration and R1 candidate | Deployment configuration, backup and restore, security review, then the **R1 baseline decision (W11)** |
| G | #16–#17 | Phase 18A, 18B, Roadmap V3.1 | Evidence governance, conditional acceptance, weakness register |

## 4. Procedure for each PR (owner-run)

For PR *n* (base already `main`):

1. Re-run CI on the PR if its last run is older than any change to `main`. For **#12**, re-run the failed `test`
   job. If it fails again, the owner decides whether to merge with the known flaky failure (it is fixed by #13,
   which merges next) or to wait for #13's review.
2. Review the diff and record approval on the PR.
3. Merge with **Create a merge commit**.
4. Wait for CI on `main` to pass (§5 checks).
5. Edit PR *n+1*: set its base to `main`, and check that the commit list shows only that PR's commits.

Equivalent commands (the owner runs these; I will not run them without explicit authorization):

```bash
gh pr merge 1 --repo 09Tanish/MEDI-Assitant --merge
```

```bash
gh pr edit 2 --repo 09Tanish/MEDI-Assitant --base main
```

## 5. Checkpoint verification (after each stage, on `main`)

* CI on `main`: all jobs pass (tests, security, frontend, container, RAG and NCD evaluations as they exist at that
  stage).
* Migrations upgrade from empty to the stage's head revision on PostgreSQL 16, and downgrade by one revision.
* Original MediBot regression: `tests/test_chatbot.py`, `tests/test_emergency.py` and anonymous `/api/chat` access.
* From stage D onward: `python tools/change_control.py --check` and `python tools/check_traceability.py`.
* Frozen emergency evaluation: 0 misses.
* After stage F: the R1 candidate's own checks (`docs/quality/R1_RELEASE_ACCEPTANCE.md`) are re-run on `main`.
* After stage G: the full Phase 18B verification set (`docs/architecture/PHASE18B_EVIDENCE_INTELLIGENCE.md` §8).

The result of each checkpoint is recorded in §8.

## 6. Recommended repository settings (owner decision)

* **Protect `main`** before stage A:
  * require a pull request;
  * require the CI checks to pass;
  * block force-pushes and deletion.

  This is recommended but not required by the plan.
* Keep "delete head branch on merge" **off** until stage G is complete, so that retargeting stays explicit and the
  branches named in phase records remain available.
* After stage G, keep the branches for traceability, or tag their heads (for example `phase13-r1-candidate` at
  `121300a`) before deleting them.

## 7. Tags and rollback

* Before stage A: tag `pre-integration` at `497ef26`.
* After stage F and the R1 decision: tag `r1-baseline` at the merge commit named in the decision.
* After stage G: tag `phase18-conditional`.
* **Rollback:** revert the stage's merge commits in reverse order (`git revert -m 1 <merge>`), and run the migration
  downgrades on any database that was upgraded. No deployment exists, so integration affects no users.

## 8. Checkpoint record

| Stage | Authorized by / date | Merge commits | CI on `main` | Checks (§5) | Notes |
|---|---|---|---|---|---|
| A | — | — | — | — | not started |
| B | — | — | — | — | not started |
| C | — | — | — | — | not started |
| D | — | — | — | — | not started |
| E | — | — | — | — | not started |
| F | — | — | — | — | not started; R1 decision (W11) pending |
| G | — | — | — | — | not started |

## 9. Authorization

| Decision | By | Date | Scope |
|---|---|---|---|
| Plan authorized (W12, pre-Phase 20) | Repository owner, GitHub `09Tanish` (instruction in the Claude Code session recorded in `docs/quality/R1_BASELINE_DECISION.md`) | 2026-12-18 | The plan only: bottom-up order #1–#17 with GitHub merge commits, history and change-control evidence preserved, and PR diffs and CI revalidated after each merge |
| Merge timing | Same | 2026-12-18 | **No merges now.** Each stage (A–G) is authorized separately after review |
| PR #12 CI | Same | 2026-12-18 | The failed `test` job must not be ignored. Before stage E: a successful rerun, or documented regression verification using the fix in #13 |
| Branch protection | Same | 2026-12-18 | Protect `main` before stage A, subject to owner permissions: pull-request-only changes, relevant CI checks required, no force-push or deletion |
| Baseline (W11) | Same | 2026-12-18 | Conditional engineering baseline `ac7b82e29e3843bc0977bb8a731a07b2fd61ba9f` for Phase 20 research engineering only (`docs/quality/R1_BASELINE_DECISION.md`) |

The plan is authorized. W12 remains `in_progress` until the merges are authorized and completed and the Phase 25
integration verification passes. Preconditions before stage A: branch protection on `main`. Before stage E: the
PR #12 CI condition.

## 10. Questions put to the owner (answered 2026-12-18; see §9)

1. Approve the merge-commit method and the bottom-up order?
2. Integrate the R1 stages (A–F) before Phase 20, or only authorize the plan now and merge later? Rule 12 requires
   the plan, not the merges, before Phase 20.
3. Accept #12's known flaky failure at merge time, or require a green re-run?
4. Enable branch protection on `main` before stage A?
5. Who records the R1 baseline decision (W11), and where? Proposed: `docs/quality/R1_BASELINE_DECISION.md`, at stage F.

## 11. Update for the full stack (Phase 25, 2026-12-23)

**No merge was performed or authorized by this update.** The plan of sections 2 to 9 stays in force. Pull requests #18 and later
were added after it and need the owner's authorization in the same way.

**Checked on 2026-12-23:** `main` is still `497ef26` and has no branch protection. Pull requests #1 to #26 are open and form one line.
In a scratch clone, #1 to #25 and then #26 can be merged in order: the first 25 were merged one by one without a conflict, and every
result was identical to the files of that pull request. #26 and the Phase 25 pull request extend the same line. Migrations form one
chain, `0001` to `0020`, each with a downgrade.

| Pull request | Phase | Head | Commits | Migrations | CI at head |
|---|---|---|---|---|---|
| #17 (moved since section 1) | 18B | `111ab61` | 4 | 0014 | 12/12 |
| #18 | 20 Data quality | `ab00afc` | 2 | 0015 | 12/12 |
| #19 | 21 Document intelligence | `c3169a1` | 2 | 0016 | 12/12 |
| #20 | 18C Knowledge completion | `fb8cd84` | 4 | — | 12/12 |
| #21 | 20B Data-quality completion | `8ef9dba` | 11 | — | 12/12 |
| #22 | 21B OCR completion | `9a2350d` | 10 | 0017 | 12/12 |
| #23 | 23 Cardiovascular methods | `959c3b3` | 4 | 0018 | 12/12 |
| #24 | 19 AI reliability | `31ff4df` | 7 | — | 12/12 |
| #25 | 22 Patient experience | `c8d7adf` | 4 | 0019 | 12/12 |
| #26 | 24 Safety and security | `ea568ef` | 3 | 0020 | 12/12 |
| #27 | 25 Final integration | `f43e736` | 2 | — | 12/12 |

Proposed further stages, each with its own authorization and the section 5 checks:

| Stage | Pull requests | Review focus |
|---|---|---|
| H | #18, #19 | Original values are never changed; uncertain readings need a check |
| I | #20, #21, #22 | Sources and licences; background reading of reports |
| J | #23, #24 | Estimates stay off; emergency handling |
| K | #25, #26, Phase 25 | Patient pages; security; release configuration |

Before stage A the owner needs to protect `main`. **Security fixes sit at the top of the stack**, so do not deploy an earlier stage:
the missed overdose wording, for example, is only fixed from #26 on. After the last stage, run the Phase 25 checks again on `main`
(W12) and look for the first scheduled run of the weekly source check (W06).

## 12. Update after the audit packages (2026-12-24)

**No merge was performed or authorized by this update.** Sections 2 to 11 keep the state of their dates. `main` is still `497ef26` without
protection. 35 pull requests are open in one line; the ones below were added after section 11. They need the owner's authorization in the same way.

| Pull request | Content | Head |
|---|---|---|
| #28 | Audit package 1 | `b3b25e6` |
| #29 | Audit package 2 | `403e2d3` |
| #30 | Audit package 3 | `3067373` |
| #31 | Audit package 4 | `a9590ea` |
| #32 | Audit package 5 | `2162615` |
| #33 | Audit package 6 | `32e27d3` |
| #34 | Audit package 7 | `0dbb09f` |
| #35 | Final corrections | see the pull request |

Proposed stage L: #28 to #35 after stage K. Do not deploy an earlier stage: emergency, account and chart fixes sit at the top of the stack.

## 13. Controlled integration of all 35 pull requests (2026-12-25)

**Prepared, not authorized. Nothing was merged and `main` was not changed.** This section extends sections 2 to 12 and keeps them as
dated history. Where it differs from them, the owner decides. Evidence, matrix and trial results:
[FINAL_INTEGRATION_READINESS.md](FINAL_INTEGRATION_READINESS.md).

### 13.1 Order and batches

The order is fixed by the content: #1, #2, … #35. Each branch contains the one before it, and each migration needs the previous one.
The stages of sections 3, 11 and 12 become the batches; none was moved.

| Batch | Pull requests | Migrations at the end | Main question for the reviewer | Reviewer |
|---|---|---|---|---|
| A | #1–#4 | 0005 | Accounts, consent, roles, encryption; the original chat stays free to use | Engineer, security |
| B | #5–#7 | 0008 | Can an unapproved score, rule or program run? | Engineer, clinician |
| C | #8–#9 | 0009 | Permission to use each source | Engineer, legal, clinician |
| D | #10–#11 | 0011 | Missing values; release gates | Engineer, clinician |
| E | #12–#14 | 0012 | Whose records can the assistant read? | Engineer, security |
| F | #15 | 0012 | Production settings, backup | Engineer, security |
| G | #16–#17 | 0014 | Source quality, retractions | Engineer, clinician |
| H | #18–#19 | 0016 | Are original values ever changed? | Engineer, laboratory |
| I | #20–#22 | 0017 | Uncertain readings; background work | Engineer, laboratory |
| J | #23–#24 | 0018 | Estimates stay off; emergencies come first | Engineer, clinician |
| K | #25–#27 | 0020 | Patient pages, limits, sealed audit log | Engineer, security |
| L | #28–#35 | 0022 | Emergencies, sign-in, reports, operation, corrections | All of the above |

### 13.2 How to merge: a decision for the owner

| | Way 1: one merge of #35 (**recommended**) | Way 2: one merge per batch | Way 3: one merge per pull request |
|---|---|---|---|
| Merges into `main` | 1 | 12 | 35 |
| Result | identical to `b7dc8fb` | identical at the end | identical at the end |
| States of `main` that must not be used | none | 11, without the later safety corrections | 34, the same |
| Works with the proposed protection | yes | **no** | **no** |
| Commit history | complete | complete | complete |

Ways 2 and 3 clash with the proposed protection twice. The check `required` exists only from #31 on. The rule "up to date with `main`"
would also force a new commit onto every remaining branch after each merge, which would move frozen commits. They are possible only
with a weaker protection until batch L. The plan authorized on 2026-12-18 (section 9) is way 3 for #1–#17, so **way 1 needs a new decision
by the owner**. In way 1 the batches are the units of review: all twelve are approved before the one merge.

**Always "Create a merge commit".** Squash and rebase would replace 148 commits whose identifiers are cited in the evidence.

**The other 34 requests.** GitHub marks a request as merged when its commits reach *its own* base branch. #1 has `main` as base and is
marked. #2 to #34 have other bases and stay open. Close them by hand with a link to the merge. Their pages and differences stay readable.
Do not delete their branches.

### 13.3 Checks after each batch

For each batch approval (way 1) or batch merge (ways 2 and 3):

1. The tree of the batch end equals the last pull request of the batch (`git rev-parse <commit>^{tree}`).
2. CI of that commit is green. For #12 use the green run of #13, which holds the correction of the unreliable test; the owner confirms
   that this meets the condition of section 9.
3. Upgrade from empty to the migration in the table, one step back, and up again, on PostgreSQL 16.
4. The original chat answers without an account, and emergency wording gets 112 or 14416.
5. From batch D: `tools/change_control.py --check` and `tools/check_traceability.py`.
6. The reviewer's name, date and findings are entered in section 13.7.

A finding is corrected on a new branch on top of #35, never in an earlier branch.

### 13.4 Final release verification, on `main` after the last merge

* `git diff b7dc8fb54c57049c6935254d36535acd1ec99edf main` shows nothing.
* All 16 CI checks green on the merge commit, including `required`, the container job with backup and restore, and `windows-demo`.
* `python tools/demo.py setup --again`, `start`, then `tools/browser/demo_check.js`: 350 of 350.
* The five governance checks, and the four evidence hashes in `governance/research_demo_baseline.json`.
* Production settings: every clinical gate closed, emergency help open.
* First weekly run of `scheduled-checks.yml` (W06). It starts to run by itself once it is on `main` and contacts the sources' websites.
* W12 is closed by the owner, not by the developer.

This verifies the integration. **It is no release, no clinical approval and no permission to deploy.**

### 13.5 Migrations

One chain, `0001` to `0022`, no branch in it and no migration changed by a later pull request. Going down keeps the original chats and
accounts of the kept tables but **deletes every table that the later step added**. `messages.refs` stays after `0022` on purpose.
With real data, go back by restoring a backup ([runbook](../operations/DEPLOYMENT_RUNBOOK.md), section 9), never by going down.

### 13.6 Rollback of the code

| Situation | Step |
|---|---|
| Before a merge | Nothing to undo |
| After a merge | `git revert -m 1 <merge commit>` on a new branch, then a pull request. Several merges: newest first |
| Database already upgraded | Stop the service and restore the backup taken before the upgrade |
| **Bring the work back after a revert** | **Revert the revert.** Merging #35 a second time brings nothing back: Git counts it as merged |

Do not reset or force-push `main`.

### 13.7 Batch record

| Batch | Reviewed by / date | Findings | Owner's authorization | Merge commit | Checks |
|---|---|---|---|---|---|
| A to L | — | — | — | — | not started |

## 14. Update for the VITA remediation, #36 (2026-12-25)

**The owner approved the strategy: human review in 12 batches, then one merge commit into `main`. Nothing is merged yet, and the merge needs its own
authorization.** Section 13 stays valid with these changes:

* Batch L becomes #28 to **#36**. #36 stands directly on the frozen commit `b7dc8fb`; no earlier branch moved.
* The one merge is the merge of **#36** instead of #35. After it, `git diff <head of #36> main` must show nothing, and `git diff b7dc8fb <head of #36>` is exactly this package.
* No new migration (still `0001` to `0022`), no new package, no changed production setting.
* The frozen baseline is not what would reach `main`; it stays reachable as `b7dc8fb`. The optional tag still belongs on `b7dc8fb`.
* `demo_check.js` now makes 362 checks instead of 350.
* Extra questions for the reviewers of batch L: can a greeting hide an emergency (`preventvital/knowledge/phrasing.py`)? Is spelling repair acceptable for names of
  conditions? May tiles count quotations? Can a development server be reached from outside (`preventvital/local_only.py`)?
* IR-06 is corrected in #36, awaiting review. IR-01 to IR-05, IR-07 and IR-08 are unchanged.

## 15. Update for #37 to #42 (2026-12-26)

**Proposal, not yet approved by the owner. Nothing is merged.** Sections 13 and 14 stay valid with these changes; details in the
[Phase 17 strategy](../operations/phase17/INTEGRATION_AND_RELEASE.md):

* A 13th batch **M**: #37 to **#42**. The one merge becomes the merge of **#42**; afterwards `git diff <head of #42> main` must show nothing.
* Migrations `0001` to `0024` (`0023` in #39, `0024` in #42). Rehearse them on a copy with invented data first.
* The frozen baseline stays `b7dc8fb`; no earlier branch moved.
* IR-01 to IR-05, IR-07 and IR-08 are unchanged: no protection of `main`, no second person, unknown hosts that follow `main`.

## 16. Update for #43 (2026-12-27)

**Proposal, not yet approved by the owner. Nothing is merged.** Batch M becomes #37 to **#43**, and the one merge becomes the merge of **#43**. It adds papers, one
program that writes a page, and tests: no migration, no package, no code of the service.

## 17. Update for #44 (2026-12-27)

**Proposal, not yet approved by the owner. Nothing is merged.** Batch M becomes #37 to **#44**, and the one merge becomes the merge of **#44**. It adds a plan, a
prototype page that the service does not deliver, records and one test: no migration, no package, no code of the service.

## 18. Update for #45 (2026-12-27)

**Proposal, not yet approved by the owner. Nothing is merged.** Batch M becomes #37 to **#45**, and the one merge becomes the merge of **#45**. It adds a study, a register of
ownership, records and one test: no migration, no package, no code of the service. Folders should move (SEP-7) only after this stack is merged.

## 19. Update for #46 (2026-12-27)

**Proposal, not yet approved by the owner. Nothing is merged.** Batch M becomes #37 to **#46**, and the one merge becomes the merge of **#46**. It changes pages, links and one
sentence, and adds a page for unknown addresses: no migration, no package, no rule.

## 20. Update for #47 (2026-12-27)

**Proposal, not yet approved by the owner. Nothing is merged.** Batch M becomes #37 to **#47**, and the one merge becomes the merge of **#47**. It adds help rows and texts to
PreventVital's pages, a question back for unclear names of medicines, and two tools: no migration, no package, no emergency rule. The unfinished branch `feature/preventvital-ai04-safety` is replaced by it and is not to be merged.

## 21. Update for #48 (2026-12-27)

**Proposal, not yet approved by the owner. Nothing is merged.** Batch M becomes #37 to **#48**, and the one merge becomes the merge of **#48**. It moves the shared emergency rules, refusals and texts into
`medical_safety/` and keeps the old names as doors: no migration, no package, no changed rule or text. A reviewer should compare the moved files with the old ones (`git log --follow`, `git diff -M -C`) and repeat `tools/safety_snapshot.py`.

## 22. Update for #49 (2026-12-27)

**Proposal, not yet approved by the owner. Nothing is merged.** Batch M becomes #37 to **#49**, and the one merge becomes the merge of **#49**. MediBot's addresses move from `app.py` to `medibot_app.py`, and each application gets a start of its own:
no migration, no package, no changed rule or text. The joint start stays the default of the image. A reviewer should compare the moved addresses (`git diff -M -C`) and read `preventvital/server.py`, `medibot_settings.py` and the key handling in `preventvital/config.py`.

## 23. Update for #50 (2026-12-27)

**Proposal, not yet approved by the owner. Nothing is merged.** Batch M becomes #37 to **#50**, and the one merge becomes the merge of **#50**. No migration, no package, no moved row, no changed rule or text. The joint start and `render.yaml` work as before without any new setting.
A reviewer should read `governance/database_access.json`, `preventvital/data_access.py` and `tests/integration/test_data_border.py`. Whoever starts MediBot alone in production has to create its role first ([runbook](../operations/DEPLOYMENT_RUNBOOK.md), section 1).

## 24. Update for #51 (2026-12-29)

**Proposal, not yet approved by the owner. Nothing is merged.** Batch M becomes #37 to **#51**, and the one merge becomes the merge of **#51**. It has two migrations: `0025` (stop per application) and `0026`
(entries of deletions). Both only add; an older version does not start on a database that has them, so a rollback after the merge needs the copy made before it. It also pins the base image, replaces most pages of PreventVital and
divides releases, stops and images per application. No package was added to the server. What was checked: [completion report](COMPLETION_REPORT.md).
