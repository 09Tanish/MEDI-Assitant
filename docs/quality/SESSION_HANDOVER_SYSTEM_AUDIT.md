# Session handover for the system audit

Date: 2026-12-23. **State: stopped, waiting for the owner's system audit specification.**

## Frozen subject

| Item | Value |
|---|---|
| Commit | `f43e736297c86193b809a980a4995d3237037f26` |
| Branch and pull request | `feature/preventvital-phase25-final-integration`, #27 |
| CI | Runs 51275089077 and 51275078697, 12 of 12 jobs passed |
| Local regression | 2,166 passed, 4 skipped; 59 component tests |
| Database revision | `0020` |
| `main` | `497ef26`, unchanged; #1 to #27 open, none merged |

These records are on `records/phase25-acceptance-audit-baseline`: documents and one governance record only. The code is the
same as in the frozen commit.

## Milestones

24 of 24 engineering milestones delivered; 24 of 28 in the full roadmap. Phases 14 to 17 not started. Conditionally accepted: Phases
18 to 25. Clinical approvals: 0. Merged: 0. Deployed: no.

## Read in this order

1. `docs/quality/SYSTEM_AUDIT_READINESS.md`: evidence and gaps in 14 areas, technical debt
2. `docs/architecture/PHASE25_FINAL_INTEGRATION.md`: integration results
3. `docs/architecture/PHASE24_SAFETY_SECURITY.md` and `docs/security/THREAT_MODEL.md`
4. `docs/quality/WEAKNESS_REMEDIATION_REGISTER.md`, `docs/safety/HAZARD_REGISTER.md`, `docs/quality/KNOWN_LIMITATIONS.md`
5. `docs/evaluation/evidence_index.json`: list of result files with hashes
6. `governance/phase22_24_25_acceptance_2026-12-23.json`: decision, unmet targets, external blockers

## Carried forward unchanged

* **28 weaknesses, 0 closed.** In progress (17): W01, W02, W03, W04, W05, W06, W07, W08, W12, W13, W14, W16, W17, W18, W20, W24, W25. Open (7): W09, W10, W21, W23, W26, W27, W28. Remediated, waiting for
  verification (4): W11, W15, W19, W22.
* **81 hazards, all open**, without severity or probability from a clinician.
* **Unmet targets:** Hit@4 93.0% (96.5%); all-language hold-out 82.8% (90%); complete laboratory results 79.8% (98%); whole reports
  50.7% (90%); ABDM 28 errors (0).
* All clinical release gates stay closed.

## Rules in force

No merge, deployment, Phase 14 work or new feature. Do not repeat research or rerun unchanged tests: use the recorded results for
the frozen commit. Synthetic data only. Never close a weakness or hazard without evidence. Emergency handling comes first.

## Points the audit specification should settle

1. Scope and depth, and whether the audit may change anything or only report.
2. Who audits. A review by the developer is not independent.
3. Whether new, separately written test sets will be supplied.
4. Severity scale and what counts as blocking.
