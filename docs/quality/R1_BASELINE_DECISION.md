# Baseline decision before Phase 20 (W11)

**Recorded decision of the repository owner.** This file was written by the engineering assistant on the owner's
instruction and repeats that instruction without adding to it. Weakness W11 stays open (as
`remediated_pending_verification`) until the owner confirms this record (§5).

## 1. Decision

| Item | Value |
|---|---|
| Decision | **Conditional engineering baseline authorization** |
| Authorized by | Repository owner: GitHub account `09Tanish`, owner of `09Tanish/MEDI-Assitant` with admin permission. It is the account authenticated for the session in which the instruction was given. |
| Channel | Written instruction in the Claude Code session `https://claude.ai/code/session_01WGRqY3AWFujd3m6u6BtKgD` |
| Date | 2026-12-18 |
| Pinned baseline commit | `ac7b82e29e3843bc0977bb8a731a07b2fd61ba9f` (head of `feature/preventvital-phase18b-evidence-intelligence`, PR #17) |
| Purpose | **Strictly** the pinned baseline for **Phase 20 research engineering** |
| Recorded by | Engineering assistant (Claude), on the owner's instruction |

Owner's wording: "I authorize this commit strictly as the pinned baseline for Phase 20 research engineering. This
does not authorize public deployment, clinical release, production use, clinical approvals or merging the existing
PRs. All 12 weaknesses remain subject to their documented acceptance and verification requirements."

## 2. What this decision does **not** authorize

* Public deployment or production use.
* Clinical release, or any clinical approval. No clinical release gate changes, and production gating of
  unapproved clinical capabilities stays in place.
* Merging any of PRs #1–#17. Each integration stage will be authorized separately (`docs/quality/INTEGRATION_PLAN.md`).
* Closing any weakness. All of W01–W12 keep their acceptance criteria and verification methods.
* R1 release acceptance. `docs/quality/R1_RELEASE_ACCEPTANCE.md` remains **conditional**. Conditions 1, 9 and 12
  there are still not, or only partly, met.

## 3. Verification of the pinned commit (2026-12-18)

* The commit exists on `origin`, and its full hash matches the instruction.
* Its message is "Draft integration plan for PRs #1-#17 (W12), awaiting owner authorization".
* GitHub Actions on that exact commit: **12 of 12 check runs succeeded**.
* It contains the Phase 13 R1 candidate `121300a`, which is an ancestor. On top of that candidate it adds 8 commits:
  Phase 18A, Phase 18B, Master Roadmap V3.1 and the integration plan.
* Local verification of the Phase 18B code at `620cc16` is in
  `docs/architecture/PHASE18B_EVIDENCE_INTELLIGENCE.md` §8: full suite, PostgreSQL, real embeddings and the
  frontend. The two later commits change documentation, governance data and tests only. Governance tests pass and
  CI covers them.

## 4. Integration plan decisions recorded at the same time

1. **Merge strategy.** Approved: bottom-up, #1 to #17, using GitHub merge commits. The original commit history and
   change-control evidence are preserved. PR diffs and CI are revalidated after each merge.
2. **Merge timing.** No merge now. Integration stages are authorized separately after review.
3. **PR #12 CI.** The failed `test` job is not ignored. Before the affected changes are integrated, either a rerun
   must pass, or regression verification using the fix in PR #13 must be documented.
4. **Branch protection.** Before the first integration stage, `main` is protected, subject to the owner's
   permissions: changes only through pull requests, relevant CI checks required, and destructive branch operations
   blocked.
5. **Baseline.** This record.

## 5. Status of the Phase 20 gate (Master Roadmap V3.1, rule 12)

| Gate condition | Status |
|---|---|
| (a) Owner review and an explicit baseline decision recorded in the repository (W11) | **Recorded** by this file. W11 becomes `remediated_pending_verification`. It closes when the owner confirms this record, for example by approving the commit that adds it. |
| (b) Integration plan prepared for the owner's authorization (W12) | **Authorized** 2026-12-18, with the conditions in §4. W12 stays `in_progress`: the merges and the Phase 25 verification are outstanding. |

Phase 20 work starts from a newly pinned, verified commit: the commit that adds this record, once its CI has
passed. It must not change the restrictions in §2.

## 6. Extension to Phase 21 (recorded 2026-12-18)

The authorization in §2 was strictly for Phase 20. Before Phase 21 started, the developer asked the repository owner
whether to extend it. The owner chose **"Extend to Phase 21"** in answer to this question: extend the authorization so
that Phase 21 research engineering can start from the Phase 20 head `ab00afcb43a4a0ea43663cfe149fa11ecc604b3d` on a new
branch stacked on PR #18, still with no merges, no deployment and no clinical use.

| Item | Value |
|---|---|
| Baseline | `ab00afc` (PR #18 head; 12/12 CI checks passed; open, not merged) |
| Branch | `feature/preventvital-phase21-document-intelligence` |
| Purpose | Phase 21 research engineering only |
| Not authorized | Merges, changes to `main`, deployment, public exposure, clinical use, clinical approvals |

All other restrictions in §2 and decisions in §4 are unchanged. Phase 23 needs a separate decision after Phase 21 is
reviewed.

## 7. Extension to Phase 23 (recorded 2026-12-22)

The repository owner conditionally accepted Phases 18C, 20B and 21B for engineering progression
(`governance/remediation_acceptance_2026-12-22.json`). The owner then issued the Phase 23 specification with the instruction
"Begin Phase 23 implementation". Together these are the separate decision that §6 required.

| Item | Value |
|---|---|
| Baseline | `9a2350d` (PR #22 head; CI green; open, not merged) plus CHG-2026-022 (`96f9775`) |
| Branch | `feature/preventvital-phase23-clinical-research-methodology` |
| Purpose | Phase 23 research and engineering only |
| Not authorized | Merges, changes to `main`, deployment, clinical approvals, activation of any model, Phase 19 |

All other restrictions are unchanged.

## 8. Extension to Phase 19 (recorded 2026-12-22)

The repository owner conditionally accepted Phase 23 and authorized Phase 19 research engineering. Phase 23 is not complete:
no model is approved and every clinical release restriction stays in force.

| Item | Value |
|---|---|
| Baseline | `959c3b3` (PR #23 head; both CI workflows green; open, not merged) |
| Branch | `feature/preventvital-phase19-ai-reliability` |
| Purpose | Phase 19 research and engineering only |
| Not authorized | Merges, changes to `main`, deployment, clinical approvals, unreviewed medical translations |

## 9. Overnight engineering progression: Phases 19, 22, 24 and 25 (recorded 2026-12-22)

The owner then authorized unattended engineering progression through Phases 19, 22, 24 and 25, in that order
(`governance/overnight_engineering_authorization_2026-12-22.json`). This is **owner-authorized conditional engineering
progression, not independent clinical approval**. It replaces the manual pauses between these four phases only. Each phase
must pass the seven gate conditions in the record and gets its own stacked pull request. Work stops after Phase 25.

## 10. Phase 19 accepted; Phases 22, 24 and 25 confirmed (recorded 2026-12-23)

The owner accepted Phase 19 for engineering progression and asked for Phases 22, 24 and 25 to run one after another under
the section 9 gate (`governance/phase19_acceptance_2026-12-23.json`). This replaces the "stop after Phase 22" line in the
Phase 22 specification. It is **not clinical approval** and Phase 19 is not complete: Hit@4 stays at 93.0% against a
96.5% target, and its evaluation was written by the developer. Work stops after Phase 25.

## 11. Phases 22, 24 and 25 accepted; implementation frozen (recorded 2026-12-23)

The owner conditionally accepted Phases 22, 24 and 25 for engineering progression
(`governance/phase22_24_25_acceptance_2026-12-23.json`). With them, all **24 engineering milestones are delivered**. The roadmap keeps
its **28 milestones**: 14, 15, 16 and 17 have not been started.

The implementation is **frozen at `f43e736`** (PR #27) until the owner's system audit specification. The 28 weaknesses, 81 open
hazards, unmet targets, external blockers and release gates stay as they are. This is not clinical approval and authorizes no
merge, deployment, Phase 14 work or new feature.
