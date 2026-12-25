# Final integration readiness

**Date:** 2026-12-25. **Scope:** all 35 pull requests of `09Tanish/MEDI-Assitant`, prepared for a controlled integration.
**Not done:** no merge, no change of `main` or of a pull-request branch, no deployment, no tag or release published, no clinical function
switched on. This page is on the branch `records/integration-readiness`, so that the frozen commit of #35 does not move.

> **The review in section 3 is an internal review by the AI system that also wrote the code. It is not an independent review, not a
> human approval and not a penetration test.** No person has reviewed any of the 35 pull requests.

> **Later on the same day:** the owner accepted this report conditionally and approved the strategy of section 1, without a merge now. The report describes the 35
> requests up to `b7dc8fb` and is not rewritten. What [#36](VITA_REMEDIATION.md) changes: [plan, section 14](INTEGRATION_PLAN.md).

## 1. Result

| Question | Answer |
|---|---|
| Can the work be merged technically? | **Yes.** All 35 merge without a conflict, and the result is exactly the frozen prototype |
| May it be merged now? | **No.** Human review, a second person with approval rights and the owner's authorization are missing |
| May it be used for patients? | **No**, also not after the merge. All clinical, legal and security blockers remain (section 9) |
| Recommended way | Review in twelve batches, then **one** merge of [#35](https://github.com/09Tanish/MEDI-Assitant/pull/35) with a merge commit |

New points that the owner should know before deciding: IR-01 to IR-05 in section 4.

## 2. Verified repository status

Read from GitHub and Git on 2026-12-25.

* `main` is at `497ef269d1a12ad365bee05477a61d6a8b010764`, unchanged, **without protection or rules**.
* 35 requests, all open, none a draft, none with a requested reviewer. GitHub reports no conflict for any.
* One straight line: each request starts exactly at the head of the one before. 148 commits, no merge commit in between, no change
  contained twice (compared by content, without generated pages and data).
* CI at the head: 34 of 35 fully green; #35 has 32 of 32. **#12 has one failed check** (an unreliable test, corrected in #13, which is green).
* Migrations `0001` to `0022` form one chain. No request changes a migration of an earlier one.
* API: no request removes a path under `/api`. #14 replaced six page addresses by the new interface. The 15 API routes of the original
  chat remain; its own code changed (emergency wording, release gate, storage).
* A pinned list of all Python packages (`requirements.lock`) exists **only from #26 on**. Earlier states cannot be rebuilt exactly.
* Advisory check of the pinned packages repeated today: 64 packages, one accepted advisory (Pillow), nothing new. Web packages: 0.
* A search of all 148 commits for common key formats, and of file names for key files and databases, found nothing.
* Governance: change control, traceability, assurance pages, evidence index and audit register pass. The four evidence hashes of the
  baseline record are unchanged.

**Other branches.** All are contained in #35, except one commit:

| Branch | State |
|---|---|
| `feature/preventvital-phase0-audit`, `audit/system-audit-2026-12` | contained in the line; not needed for the merge |
| `records/*` of packages 2 to 7, phase 25 and the final evaluation | contained, except `records/package6-acceptance`: one extra commit. Its record is in #35 word for word; only a status line differs |

They are historical evidence. **Recommendation: delete none before the integration is verified.**

### Integration matrix

"Sec." and "Clin." count changed files in security code (accounts, keys, consent, settings) and in clinical safety code (original chat,
emergency rules, release gates, governance). "New routes" is counted from the source text. "Host" is `render.yaml`.
Every request depends on the one above it; #1 depends on `main`. No request has a conflict.

| PR | Batch | Content | Head | Commits | Files | + / − | Migrations | New routes | Dependencies | Sec. | Clin. | CI |
|---|---|---|---|---:|---:|---|---|---:|---|---:|---:|---|
| [#1](https://github.com/09Tanish/MEDI-Assitant/pull/1) | A | Foundation: accounts, consent, privacy | `4a2e4e4` | 4 | 55 | 4,483 / 10 | 0001 0002 | 24 | Python, CI, host | 19 | – | 2 of 2 |
| [#2](https://github.com/09Tanish/MEDI-Assitant/pull/2) | A | Laboratory reports | `58080a5` | 2 | 54 | 4,745 / 25 | 0003 | 14 | Python, CI, host | 4 | – | 2 of 2 |
| [#3](https://github.com/09Tanish/MEDI-Assitant/pull/3) | A | Medical search | `5239c4f` | 1 | 51 | 5,998 / 17 | 0004 | 15 | Python, CI, host | 2 | 1 | 4 of 4 |
| [#4](https://github.com/09Tanish/MEDI-Assitant/pull/4) | A | Laboratory interpretation | `2be8a8f` | 1 | 48 | 4,542 / 25 | 0005 | 12 | CI | 2 | 7 | 4 of 4 |
| [#5](https://github.com/09Tanish/MEDI-Assitant/pull/5) | B | Vital Score | `54b6470` | 3 | 39 | 3,400 / 36 | 0006 | 9 | – | 2 | 3 | 4 of 4 |
| [#6](https://github.com/09Tanish/MEDI-Assitant/pull/6) | B | Risk engine | `5d494ce` | 3 | 34 | 3,398 / 133 | 0007 | 9 | – | 1 | 1 | 4 of 4 |
| [#7](https://github.com/09Tanish/MEDI-Assitant/pull/7) | B | Preventive programs | `a1ac595` | 3 | 36 | 5,030 / 16 | 0008 | 14 | – | 1 | 2 | 4 of 4 |
| [#8](https://github.com/09Tanish/MEDI-Assitant/pull/8) | C | NCD and cardiac knowledge | `3e40573` | 2 | 396 | 50,970 / 39 | 0009 | 16 | CI | 1 | 2 | 6 of 6 |
| [#9](https://github.com/09Tanish/MEDI-Assitant/pull/9) | C | Knowledge expansion (8B) | `c1c44bb` | 6 | 578 | 153,913 / 259 | – | 1 | CI | 1 | 2 | 6 of 6 |
| [#10](https://github.com/09Tanish/MEDI-Assitant/pull/10) | D | Health data | `ea459c6` | 1 | 32 | 4,517 / 7 | 0010 | 18 | – | 2 | – | 6 of 6 |
| [#11](https://github.com/09Tanish/MEDI-Assitant/pull/11) | D | Clinical assurance (9B) | `dfb20b5` | 1 | 116 | 22,129 / 35 | 0011 | 16 | CI | 2 | 20 | 8 of 8 |
| [#12](https://github.com/09Tanish/MEDI-Assitant/pull/12) | E | Personal VITA | `51181ea` | 4 | 165 | 14,831 / 163 | 0012 | 9 | web, CI | 2 | 6 | **9 of 10** |
| [#13](https://github.com/09Tanish/MEDI-Assitant/pull/13) | E | VITA tools | `c8b8624` | 2 | 57 | 6,833 / 60 | – | 1 | – | 1 | 4 | 10 of 10 |
| [#14](https://github.com/09Tanish/MEDI-Assitant/pull/14) | E | Interface redesign | `75f72d1` | 1 | 206 | 8,787 / 482 | – | +2/−6 | – | – | 5 | 10 of 10 |
| [#15](https://github.com/09Tanish/MEDI-Assitant/pull/15) | F | Integration, R1 candidate (13) | `121300a` | 6 | 110 | 4,711 / 359 | – | 1 | image, CI, host | 2 | 4 | 12 of 12 |
| [#16](https://github.com/09Tanish/MEDI-Assitant/pull/16) | G | Knowledge completion (18A) | `e122a59` | 5 | 334 | 54,174 / 10,213 | 0013 | – | CI | – | 4 | 12 of 12 |
| [#17](https://github.com/09Tanish/MEDI-Assitant/pull/17) | G | Evidence intelligence (18B) | `111ab61` | 4 | 185 | 162,367 / 3,490 | 0014 | 6 | CI | – | 9 | 12 of 12 |
| [#18](https://github.com/09Tanish/MEDI-Assitant/pull/18) | H | Data quality (20) | `ab00afc` | 2 | 142 | 8,962 / 417 | 0015 | 9 | CI | 1 | 6 | 12 of 12 |
| [#19](https://github.com/09Tanish/MEDI-Assitant/pull/19) | H | Document reading (21) | `c3169a1` | 2 | 144 | 124,607 / 355 | 0016 | 3 | Python, CI | 1 | 6 | 12 of 12 |
| [#20](https://github.com/09Tanish/MEDI-Assitant/pull/20) | I | Knowledge completion (18C) | `fb8cd84` | 4 | 285 | 102,451 / 20,840 | – | – | – | – | 4 | 12 of 12 |
| [#21](https://github.com/09Tanish/MEDI-Assitant/pull/21) | I | Data quality completion (20B) | `8ef9dba` | 11 | 113 | 7,240 / 427 | – | 1 | – | – | 7 | 12 of 12 |
| [#22](https://github.com/09Tanish/MEDI-Assitant/pull/22) | I | OCR completion (21B) | `9a2350d` | 10 | 97 | 62,213 / 378 | 0017 | 2 | CI | 1 | 4 | 12 of 12 |
| [#23](https://github.com/09Tanish/MEDI-Assitant/pull/23) | J | Cardiovascular methods (23) | `959c3b3` | 4 | 130 | 7,795 / 502 | 0018 | 5 | CI | – | 8 | 12 of 12 |
| [#24](https://github.com/09Tanish/MEDI-Assitant/pull/24) | J | AI reliability (19) | `31ff4df` | 7 | 120 | 53,315 / 403 | – | – | – | 1 | 9 | 12 of 12 |
| [#25](https://github.com/09Tanish/MEDI-Assitant/pull/25) | K | Patient experience (22) | `c8d7adf` | 4 | 170 | 3,949 / 532 | 0019 | 10 | CI | 2 | 5 | 12 of 12 |
| [#26](https://github.com/09Tanish/MEDI-Assitant/pull/26) | K | Safety and security (24) | `ea568ef` | 3 | 65 | 7,572 / 87 | 0020 | 1 | lock, image, CI, host | 8 | 7 | 12 of 12 |
| [#27](https://github.com/09Tanish/MEDI-Assitant/pull/27) | K | Final integration (25) | `f43e736` | 2 | 84 | 1,665 / 412 | – | – | – | – | 3 | 12 of 12 |
| [#28](https://github.com/09Tanish/MEDI-Assitant/pull/28) | L | Audit 1: emergencies | `b3b25e6` | 16 | 149 | 23,792 / 197 | – | – | image, CI | 2 | 15 | 12 of 12 |
| [#29](https://github.com/09Tanish/MEDI-Assitant/pull/29) | L | Audit 2: accounts | `403e2d3` | 1 | 185 | 4,571 / 840 | 0021 | 8 | CI, host | 13 | 3 | 12 of 12 |
| [#30](https://github.com/09Tanish/MEDI-Assitant/pull/30) | L | Audit 3: reports, inputs | `3067373` | 7 | 182 | 52,954 / 526 | – | 2 | – | 1 | 4 | 12 of 12 |
| [#31](https://github.com/09Tanish/MEDI-Assitant/pull/31) | L | Audit 4: engineering checks | `a9590ea` | 4 | 60 | 3,200 / 689 | – | – | test tools, image, CI | 2 | 11 | 28 of 28 |
| [#32](https://github.com/09Tanish/MEDI-Assitant/pull/32) | L | Audit 5: answers | `2162615` | 4 | 116 | 3,059 / 474 | – | – | Python, image, CI, host | 1 | 4 | 28 of 28 |
| [#33](https://github.com/09Tanish/MEDI-Assitant/pull/33) | L | Audit 6: operations | `32e27d3` | 7 | 339 | 85,328 / 7,782 | 0022 | 1 | Python, lock, image, CI, host | 23 | 23 | 28 of 28 |
| [#34](https://github.com/09Tanish/MEDI-Assitant/pull/34) | L | Audit 7: outside review | `0dbb09f` | 3 | 21 | 2,341 / 25 | – | – | – | – | 5 | 28 of 28 |
| [#35](https://github.com/09Tanish/MEDI-Assitant/pull/35) | L | Corrections, demonstration | `b7dc8fb` | 8 | 215 | 5,104 / 526 | – | – | Python, lock, test tools, CI | 1 | 6 | 32 of 32 |

Largest risks by content: #33 (339 files, storage, search index, approval service), #29 (sign-in), #26 (limits, audit log), #28 (emergencies),
#9 and #17 (large source data).

## 3. Internal engineering review

Method: reading the code at `b7dc8fb`, existing audit results, and the targeted tests of section 5. **"Holds" means that no new defect was found by these
means. It does not mean "safe" or "approved".**

| Area | Evidence | Result |
|---|---|---|
| Emergencies | The shared decision runs before any other answer in both chats and needs no account; tests passed again | Order holds. **Recognition is not good enough:** 6 of 91 crisis statements and 4 of 48 emergencies missed; 9 false alarms in 83 ([all figures](../evaluation/EMERGENCY_FIGURES.md)) |
| Clinical release gates | In production every gated function needs all its decisions; unreadable records count as closed; unreviewed text is withheld, also in saved chats | Holds in production. **Gates apply only there** (IR-06). Few people could decide many gates (IR-07) |
| Sign-in and roles | Public registration gives the patient role only; second factor for staff; limits kept in the database | Holds |
| Separation of patients | A test calls every API route without an account, as a patient on staff routes, and with another person's identifiers | Holds |
| Laboratory data | Original values kept beside corrections; uncertain readings need confirmation; photos refused in production | Holds with invented reports. **No real report was ever tested** |
| Migrations | Every step up, down and up again on both databases | Holds; see section 5 |
| Encryption and privacy | Health data, saved chats and backups encrypted; audit log append-only and sealed | Holds in tests. No legal or independent review; AUD-06-010 partly open |
| Production settings | Unsafe values stop the start; container is set to production | Holds |
| Dependencies | Pinned with hashes, advisory check | One open advisory. PDF library is AGPL, repository has no licence |

## 4. New findings of this review

None was corrected: the prototype is frozen and no development is authorized. They add to the existing findings and replace none.

| ID | Finding | Effect | Proposal |
|---|---|---|---|
| **IR-01** | After a merge is reverted, merging the same branch again restores **nothing**. Seen in the trial: all 2,718 files stayed away | Work seems lost after a rollback | Revert the revert. Tested: restores everything |
| **IR-02** | The proposed protection cannot be combined with merging step by step: the check `required` exists only from #31 on, and "up to date" would force new commits onto frozen branches | Merges blocked or evidence broken | One merge of #35 |
| **IR-03** | All 35 requests were opened by the account `09Tanish`. GitHub does not let an author approve their own request | With protection on, nobody can approve | Invite a second person with write access |
| **IR-04** | The merge guide said that GitHub marks all others as merged. This holds only for requests whose base is `main` | #2 to #34 would stay open | Guide corrected; close them by hand |
| **IR-05** | `render.yaml` on `main` describes a free service `medibot`. The new one describes a **paid** service, disk and database. If a Render account follows `main`, a merge could start a deployment. I cannot see that from here | Unwanted deployment or cost | Owner checks every host for automatic deployment **before** the merge |
| **IR-06** | `PREVENTVITAL_ENV=development` with an open network address and the debugger starts without refusal. A **missing** setting is refused, this explicit one is not | An operator's mistake would put an ungated version with a debugger on a network | Refuse it in a later, authorized correction (P2 proposed). Until then use development on `127.0.0.1` only |
| **IR-07** | The rules ask for different people in only three gates. One administrator could decide analytical validation, privacy, regulation, monitoring and the final authorization | Weak separation of duties | Owner and safety officer decide who may sign what; code change later |
| **IR-08** | Once on `main`, `scheduled-checks.yml` runs weekly and contacts the sources' websites | Expected, but starts by itself | Know it; look at the first run |

## 5. Trial integration

In a separate local copy without a connection to GitHub. The merged files are **identical** to `b7dc8fb`, so its regression evidence applies to
the merged result: CI 32 of 32, and the full suite of 2026-12-24 (2,890 passed, 24 skipped; one test changed after it and passed). It was not repeated.

| Check | Result |
|---|---|
| 35 merges, one by one | no conflict; after each, the files equal that request's |
| 12 merges, one per batch | no conflict; same |
| 1 merge of #35 | no conflict; same |
| Undo: the one merge; all 12 batches; #35 to #28 of the 35 | exactly `main`; exactly `main`; exactly #27 |
| Undo and bring back | second merge restores nothing (IR-01); revert of the revert restores all |
| 22 migrations: each up, down, up; PostgreSQL 16 and SQLite | works. Below `0022` the column `messages.refs` stays on purpose; from `0012` to `0009` one PostgreSQL rule is written differently and allows the same five values. End state identical on PostgreSQL |
| Database of the **original** MediBot | upgraded at start, chats unchanged; taken back to `0001`, chats unchanged, and the original program opened it |
| Start, accounts, separation of patients, production settings, migrations | 288 tests passed, 5 of them after the note below |
| Release gates, backup, operation, demonstration, API contract | 162 passed, 3 of them after the note below |
| Emergencies, original chat, medicine refusals, assurance, interpretation | 632 passed, 1 skipped |
| Laboratory reports | 301 passed, 3 skipped |
| Demonstration in the browser | **350 of 350** |

**Note.** Eight tests first failed or stopped because my temporary database user was not allowed to create databases. With that right they passed.
No code or test was changed.

**Not tested here:** the container image (built and checked by CI for the same files), a real host, GitHub's own merge button and protection.

## 6. Integration plan, rollback and protection

The plan is extended, not replaced: [INTEGRATION_PLAN.md, section 13](INTEGRATION_PLAN.md) has the batches, order, checks after each batch, merge
method, migrations, rollback and final verification.

**Rollback in short.** Code: `git revert -m 1`, newest first. Data: restore the backup, because going down deletes tables. Bringing back: revert the revert.
Nothing is deployed, so today a rollback affects no user.

**Protection of `main`** (owner; not applied). The settings in `governance/branch_protection_proposal.json` stay the proposal:

| Setting | Value |
|---|---|
| Changes only by pull request, one approval, not by the last person who pushed; old approvals expire | yes |
| Required check | `required`, branch up to date |
| Also for administrators | yes |
| Force push, deletion | blocked |
| *Added:* open review comments must be resolved | yes |
| *Added:* "linear history" | **off**: it would forbid merge commits |
| *Added:* squash and rebase in the repository settings | off until the integration is finished |
| *Added:* protect tags `research-demo-*` against change | yes |

Order matters: **first the second person, then the protection**, otherwise nothing can be merged.

## 7. Human review checklist

To be filled in by people. Empty means not done. An AI review does not count. How to read the code by subsystem: [review guide](REVIEW_AND_MERGE_GUIDE.md).

| # | Question | Who | Name, date, result |
|---:|---|---|---|
| 1 | Can a person see or change another person's data? | Engineer, security | |
| 2 | Sign-in, second factor, recovery, sessions, limits | Security | |
| 3 | Can any path give medical content past a closed gate? IR-06, IR-07 | Engineer, clinician | |
| 4 | Emergency and crisis wording; missed cases and false alarms | Clinician, mental health | |
| 5 | Refusal of diagnosis, dose, starting or stopping medicine | Clinician, pharmacist | |
| 6 | Is a laboratory value ever changed, invented or lost? | Laboratory specialist, engineer | |
| 7 | Units, ranges, equations; everything unapproved stays off | Clinical biochemist, statistician | |
| 8 | Migrations and restore, tried on the reviewer's own machine | Engineer | |
| 9 | Keys, backups, audit log, production settings | Security, operations | |
| 10 | Consent, deletion, export, notices under Indian law | Lawyer | |
| 11 | Licences: PDF library, sources, terminology, this repository | Lawyer, owner | |
| 12 | Does the evidence support each statement in the documents? | Independent reviewer | |
| 13 | Each batch A to L approved in the plan, section 13.7 | Reviewer, owner | |

Smallest group for the merge: one senior engineer who did not write the code, with write access. Rows 4 to 7 and 10 to 12 also need their specialists before any
use by patients.

## 8. Research release `research-demo-1.0.0`

**Verified:** the record `governance/research_demo_baseline.json` matches the repository. The baseline is `b7dc8fb54c57049c6935254d36535acd1ec99edf`, named in the
description of #35. GitHub has **no tag and no release**. The following steps are prepared and **need a separate authorization**. They work the same in PowerShell.

```bash
git fetch origin feature/preventvital-final-corrections
```

```bash
git tag -a research-demo-1.0.0 b7dc8fb54c57049c6935254d36535acd1ec99edf -m "Research demonstration baseline. Invented data only; not clinically approved, not for patients."
```

Must print `b7dc8fb54c57049c6935254d36535acd1ec99edf`:

```bash
git rev-parse "research-demo-1.0.0^{commit}"
```

```bash
git push origin refs/tags/research-demo-1.0.0
```

Optional, a release page marked as a pre-release:

```bash
gh release create research-demo-1.0.0 --repo 09Tanish/MEDI-Assitant --verify-tag --prerelease --title "PreventVital research demonstration 1.0.0" --notes "Research prototype with invented data. Not clinically approved, not for patients, not a medical device release. Start: docs/DEMONSTRATION.md. Open problems: docs/HANDOVER.md."
```

Decide the licence before a release page: without one, others have no permission to reuse the code, and the PDF library is AGPL. The push of the tag starts one CI run. The
version label in the program still reads `0.13.0 R1-rc.1` (AUD-07-005). The tag stays valid after the merge.

## 9. Findings that stay open

Nothing was closed, softened or rescored.

| Item | State | Record |
|---|---|---|
| Weaknesses | **28 of 28 open** | [register](WEAKNESS_REMEDIATION_REGISTER.md) |
| Hazards | **83 open, 0 scored** | [register](../safety/HAZARD_REGISTER.md) |
| Audit problems | 58: 30 met, 4 partly, **24 not met**, 0 formally closed; 24 block a release, 14 of them unmet | [final evaluation](../audit/FINAL_POST_OPTIMIZATION_EVALUATION.md) |
| Crisis recognition | 85 of 91 (6 missed); over several messages 47 of 50 | [figures](../evaluation/EMERGENCY_FIGURES.md) |
| PO-06, import of the library | open, deferred | [performance backlog](../audit/PERFORMANCE_BACKLOG.md) |
| New: IR-01 to IR-08 | open; the guide is corrected for IR-04 | section 4 |
| Interface proposals | recorded, not started | [deferred backlog](DEFERRED_PRODUCT_BACKLOG.md) |

### Blockers

| Blocks | What | Who can solve it |
|---|---|---|
| **The merge** | No human review; no second person who can approve; `main` unprotected; hosts not checked (IR-05); choice of the merge way; authorization | Owner, reviewer |
| **A public release page** | Licence undecided | Owner, lawyer |
| **Any use by patients** | No clinical safety officer; 0 of 1,163 library documents and 0 of 78 MediBot entries approved; missed crisis statements; no real report or patient ever tested; no penetration test; no legal opinion on privacy or medical devices; no host, mail service or person on duty | Owner with outside specialists |

## 10. Recommended sequence

| Step | Who | Done when |
|---:|---|---|
| 1 | Owner reads sections 1, 4 and 9 and chooses the merge way | decision recorded in the plan |
| 2 | Owner checks Render and other hosts for automatic deployment | confirmed off |
| 3 | Owner may authorize the tag (section 8) | tag points to `b7dc8fb` |
| 4 | Owner invites a senior engineer, then protects `main` | settings shown by GitHub |
| 5 | Reviewers work through batches A to L | section 7 and plan 13.7 filled in |
| 6 | Findings are corrected on a new branch on top of #35, if authorized | CI green, reviewer agrees |
| 7 | Owner authorizes the merge in writing | recorded |
| 8 | Base of #35 set to `main`, approval, **merge commit** | files equal `b7dc8fb` (or the corrected head of step 6) |
| 9 | Final verification (plan 13.4); close #2 to #34 with a link | all checks passed |
| 10 | Merge this records branch by its own request; decide W12 | recorded |
| 11 | Clinical, legal and security work, before any deployment | separate programme |

If step 6 adds commits, the new last request takes the place of #35 in steps 7 and 8.
