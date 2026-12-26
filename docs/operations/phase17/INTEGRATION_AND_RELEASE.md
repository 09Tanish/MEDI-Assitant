# Updated integration and release strategy (DR-06)

> **Prepared by the developer. Nothing was deployed, bought or connected. No approval, no certification, no permission to deploy.**

**No pull request was merged, no tag pushed, no release published, no setting of GitHub changed.** This page extends the
[integration plan](../../quality/INTEGRATION_PLAN.md), sections 13 and 14, whose order, batches and reasons stay valid.

## 1. State, read from GitHub and Git on 2026-12-26

* `main` is `497ef26`, unchanged and **without protection**. 41 requests are open, 0 reviewed by a person. This phase adds request 42.
* One straight line without merge commits: 165 commits up to #41. A trial merge of #41 into `main` gives exactly the files of #41, without conflict.
* The frozen prototype `research-demo-1.0.0` is `b7dc8fb` (#35), unchanged.

| PR | Content | Head | Commits | Files | + / − | Migration | CI |
|---|---|---|---:|---:|---|---|---|
| #1–#35 | [Matrix](../../quality/FINAL_INTEGRATION_READINESS.md), section 2 | `b7dc8fb` | 148 | | | 0001–0022 | #12 has one failed check, corrected in #13 |
| [#36](https://github.com/09Tanish/MEDI-Assitant/pull/36) | VITA correction | `d130ef5` | 7 | 128 | 8,412 / 623 | – | 32 of 32 |
| [#37](https://github.com/09Tanish/MEDI-Assitant/pull/37) | Phase 14 papers | `c803fd4` | 2 | 19 | 2,633 / 7 | – | 32 of 32 |
| [#38](https://github.com/09Tanish/MEDI-Assitant/pull/38) | Phase 15 papers | `2214463` | 2 | 15 | 1,316 / 4 | – | 32 of 32 |
| [#39](https://github.com/09Tanish/MEDI-Assitant/pull/39) | Two reviewers, release locks | `5e90d27` | 2 | 92 | 8,457 / 989 | 0023 | 32 of 32 |
| [#40](https://github.com/09Tanish/MEDI-Assitant/pull/40) | Phase 16 papers | `2d6216c` | 2 | 33 | 2,479 / 143 | – | 32 of 32 |
| [#41](https://github.com/09Tanish/MEDI-Assitant/pull/41) | Deletions after a restore | `a77a8d8` | 2 | 27 | 556 / 56 | – | 32 of 32 |
| #42 | Phase 17: this work | its page on GitHub | | | | 0024 | its page on GitHub |

## 2. Review in 13 batches, then one merge

Batches A to K as in the plan (#1 to #27). Changed and new:

| Batch | Requests | Migrations at the end | Question for the reviewer | Reviewer |
|---|---|---|---|---|
| L | #28–#36 | 0022 | As in the plan, sections 13 and 14 | Engineer, clinician, security, laboratory |
| **M** | **#37–#42** | **0024** | #39: can one person approve alone, can a locked function answer? #41, #42: can a restored database show anything before all seven conditions hold? Can a full server refuse an emergency? #37, #38, #40: are the papers right? | Engineer, security, clinician, lawyer |

The approved way stays: all batches approved, then **one merge commit of the last request into `main`**. It is now #42 instead of #36. This needs the owner's written
authorization, which **does not exist**. Never squash or rebase: the evidence names commits. Afterwards close #2 to #41 by hand with a link.

## 3. Protection of `main` before the merge

The proposal is in [`branch_protection_proposal.json`](../../../governance/branch_protection_proposal.json), **not applied**: check `required` green and up to date, one approval by another person, new
approval after each push, valid for administrators, no force-push, no deletion. In addition: no requirement of a linear history (it would forbid the merge commit), and a rule that protects tags `research-demo-*` and
`v*`. **A second person with write access is missing** (IR-03); the author cannot approve the own request. Check first that no host follows `main` (IR-05).

## 4. Gates

| Gate | Passed when |
|---|---|
| CI | `required` green on the merge commit: tests with both databases, clean installation, Windows demonstration, interface, security, container, answer quality |
| Safety | Emergency set without a miss of the fixed kind; change control, traceability, registers |
| Container | At most 1.5 GB; starts only when complete; no missing system update (**new**); restore rehearsal |
| Database | One chain; up from empty, one step back, up again; upgrade of a copy with invented data |
| People | Reviews of all batches; security, clinical and legal opinion for the first scope |

Green CI is necessary and proves no clinical quality.

## 5. Versions and release files

* Number `MAJOR.MINOR.PATCH`; candidates `-rc.N`. A changed medical text, rule or emergency word is at least MINOR and needs a clinical approval. Today's label `0.13.0 R1-rc.1` is older than the content
  (AUD-07-005); the owner names the next one. `research-demo-1.0.0` stays reserved for `b7dc8fb`.
* **One image for all environments**, built once from the merge commit, named by its checksum (`@sha256:…`), never by `latest`. Staging and clinical server run the same checksum.

| File of a release | Today |
|---|---|
| Image with commit inside; `/api/ready` shows it; `tools/check_release_identity.py` compares | Built in CI, not kept |
| SBOM for Python and web packages (CycloneDX) | Made in each CI run |
| SBOM and full list of flaws of the system packages | **Missing.** Only missing updates are found |
| Checksums and signature | **Missing.** Needs a registry and a key holder |
| Base image fixed by its checksum | **Missing.** `ubuntu:24.04` moves; the system updates at the build make two builds of one commit differ |
| Notes: changes, open hazards, migration, way back | To be written for each release |

**Check before installing:** checksum of the image, commit, SBOM without a new serious flaw, CI of that commit, signature once there is one.

## 6. Database changes

1. Try the upgrade on staging with invented data of the expected size, with the time it takes.
2. Announce, show the maintenance page, stop web, worker and maintenance.
3. Backup, check, copy of the list of deletions.
4. One instance runs `flask --app app preventvital migrate`, the others start with `PREVENTVITAL_SKIP_MIGRATE=1`.
5. `/api/ready`, sign in, emergency question, one own record. Then open.

`0024` only adds one table. A program from before it reports `migrations_pending`, but still answers and **does not know the lock**. Going down from `0024` is refused while a restored database is locked. Never go
down with real data: it deletes tables.

## 7. Back and recovery

| Situation | Step |
|---|---|
| Fault, database not changed, nothing written | Start the image before by its checksum |
| Database changed or new data written | Correct forward if that is safe; otherwise restore the backup from step 3 ([runbook](../DISASTER_RECOVERY_RUNBOOK.md)) |
| Restored backup and an image from before Phase 17 | **Avoid.** That image has no lock. Closed network until the current version has finished the recovery |
| Harmful answer | Emergency stop first, then decide |
| Merge was wrong | `git revert -m 1`; to bring it back revert the revert |
