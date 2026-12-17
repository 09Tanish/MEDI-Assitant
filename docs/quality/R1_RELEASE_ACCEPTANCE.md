# R1 release acceptance: research MVP release candidate

| | |
|---|---|
| Candidate | **PreventVital 0.13.0, R1-rc.1** (`preventvital/version.py`; image label `0.13.0-R1-rc.1`; `/api/ready` reports both) |
| Branch / PR | `feature/preventvital-phase13-integration-deployment`, PR #15, stacked on PRs #1–#14 |
| Date assessed | 2026-12-17 (target for Phase 13: 2027-01-04) |
| Intended use | Research MVP for demonstration and evaluation with synthetic data. **Not** a clinical service, not clinically validated, not a medical device, no production clinical readiness claimed |
| **Decision** | **CONDITIONAL: not accepted for release to real users.** Two of the twelve Phase 13 §16 conditions are unmet and two are only partly met (table below). The candidate is technically ready for owner review |

## 1. The twelve conditions (Phase 13 §16)

| # | Condition | Status | Evidence / what is missing |
|---|---|---|---|
| 1 | All required reviewed changes are integrated | **Not met** | PRs #1–#14 are open, mergeable, CI green (except a since-fixed flaky test on #12's push run), and **have 0 reviews**. The stack is linear, so this branch contains all of them, but nothing has been reviewed or merged. Only the repository owner may merge (`PHASE13_INTEGRATION_DEPLOYMENT.md` §2) |
| 2 | Database migrations are verified | Met (technical) | 0001–0012 linear; fresh install, upgrade, step downgrade and re-upgrade on SQLite and PostgreSQL 16; existing records preserved across the latest migrations (`tests/foundation/test_migrations.py`); container migrated a fresh PostgreSQL database to 0012 |
| 3 | Existing healthcare functionality works | Met (technical) | Full regression (§2); complete patient journey (`tests/integration/test_patient_journey.py`); original MediBot chat unchanged and reachable without an account |
| 4 | Privacy and authorization controls remain enforced | Met (technical, not independently reviewed) | Consent before processing, ownership 404s, staff refused, account deletion removes files (journey test); `docs/security/RELEASE_SECURITY_REVIEW.md` |
| 5 | Clinical release gates remain active | Met | No gate approved; Vital Score, risks and programs report `configuration_unavailable` in production (`test_unapproved_clinical_configurations_stay_unavailable_in_production`) |
| 6 | Unapproved medical capabilities remain disabled | Met | Production forces model mode off, refuses all model providers and Ollama (fixed in this phase, S13-1), refuses photo uploads, hides unreviewed illustrations; knowledge answers abstain until sources are reviewed |
| 7 | Critical safety defects are addressed | Met for known defects | No open critical defect in the hazard register's controls; emergency detection runs first in production (`test_readiness_and_emergency_first_in_production`). **No clinical safety officer has reviewed this** |
| 8 | Required regression tests pass | See §2 | Recorded counts below; GitHub Actions results recorded in PR #15 |
| 9 | Deployment infrastructure is verified | **Partly met** | Container built and run in production mode on PostgreSQL 16 with a persistent volume, readiness, headers, failure drills (`docs/operations/DEPLOYMENT_RUNBOOK.md` §7). **No live deployment**: no hosting account or credentials were available |
| 10 | Backup and recovery are tested | Met (local) | Create, verify, restore and rehearsal on SQLite, PostgreSQL and in the container; tamper and wrong-key rejection (`docs/operations/BACKUP_AND_RECOVERY.md` §5). Not tested on hosting infrastructure |
| 11 | Known limitations are documented | Met | `docs/quality/KNOWN_LIMITATIONS.md` |
| 12 | Release rollback is possible | **Partly met** | Versioned image; every migration has a tested downgrade; verified backups restore into a new database. No rollback drill on live infrastructure; the documented rollback for a database with real data is restore-from-backup, not downgrade |

## 2. Regression results (this branch)

Local results, 2026-12-17 (synthetic data only). GitHub Actions results for PR #15 are added to the PR once CI runs.

| Check | Result |
|---|---|
| Python suite, SQLite + PostgreSQL 16 (`PREVENTVITAL_TEST_POSTGRES_URL` set) | **1303 passed, 1 skipped, 0 failed** (16 min 34 s). The skip is the real-embedding test, run separately below |
| Re-run after the last code edits (atomic key rotation, version field): `tests/integration`, `tests/labs`, `tests/foundation`, `tests/assurance`, programs/risk/health API, with PostgreSQL | 384 passed, 0 failed |
| Real embeddings (`PREVENTVITAL_TEST_REAL_EMBEDDINGS=1 tests/knowledge/test_evaluation.py`) | 3 passed |
| Emergency evaluation, frozen sets (developer-written, not independent) | independent_v1: sensitivity 1.0 (95% CI 0.957–1.0), 0 missed, 11 false alarms on the chat path; independent_v2: sensitivity 1.0 (0.927–1.0), 0 missed, 7 false alarms |
| Claim verification, adversarial hold-out | detection 0.952 (20 of 21), false rejection 0; same as Phase 9B (1 known miss: dropped population) |
| Change control, traceability, assurance documents (`--check`) | OK, OK, OK |
| Corpus integrity and frozen evaluation builders (`--check`) | 810 files, 0 problems; 4 builders OK |
| NCD and Phase 8B evaluations | Run by the CI `ncd-eval` job (not repeated locally) |
| Frontend: typecheck, unit tests, contrast, build | clean; 20 passed; pass; built. Committed bundle rebuilt |
| Browser: routes | 23 routes × 2 layouts load, no JavaScript errors (patient); staff pages show an access message to patients |
| Browser: keyboard | 11 pages: skip link first and lands in `main`; every focus stop visibly marked (after 2 fixes) |
| Browser: axe-core 4.14.1 (WCAG A/AA) | 0 violations: patient 22 page-layouts, administrator 8, signed out 3 |
| bandit, high severity (CI form) | 0 |
| pip-audit | 8 distinct advisories (chromadb 4, orjson 4), no fixes available; assessed in `DEPENDENCY_ADVISORIES.md` |
| npm audit | 0 vulnerabilities |
| Container (production mode, PostgreSQL 16) | ready; headers; illustrations 404; failure drills; backup rehearsal (see `docs/operations/`) |

Not run: screen-reader testing (no screen reader available), live deployment checks, load beyond 8 concurrent clients.

## 3. What would change the decision

1. Repository owner reviews and merges PRs #1–#15 in order (condition 1).
2. An operator deploys to the target host with real credentials and records the runbook checks, a backup, a
   restore rehearsal and a rollback drill (conditions 9, 12).
3. Independent security review signs the `security_review` gate (and accepts or resolves S13-8 and S13-10).
4. Even then, R1 is a **research** release. Clinical capabilities stay off until each passes its own release
   gates with clinical review, which no part of this work can supply.

## 4. Sign-off

| Role | Name | Decision | Date |
|---|---|---|---|
| Repository owner | — | Pending | — |
| Security reviewer | — | Pending | — |
| Clinical safety lead | — | Pending | — |

No sign-off has been given. None may be recorded on anyone's behalf.
