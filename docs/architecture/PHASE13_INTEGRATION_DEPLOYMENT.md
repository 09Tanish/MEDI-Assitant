# Phase 13: integration, security, deployment and R1 research MVP candidate

Status: delivered as **PreventVital 0.13.0, R1-rc.1**, a **conditional** release candidate
(`docs/quality/R1_RELEASE_ACCEPTANCE.md`). PR #15, stacked on PR #14. No new clinical calculation, threshold, rule,
model or feature was added. Phases 18–25 were not started.

## 1. What this phase did

| Area (spec §) | Result |
|---|---|
| Repository verification (§3) | PRs #1–#14 verified: open, linear stack, mergeable, CI status and head hashes recorded (§2). Nothing merged (owner authorisation required) |
| Roadmap record (§4) | `docs/architecture/MASTER_PROJECT_ROADMAP.md`: phases 0–13, 8B, 9B, 14–17, 18–25, R1–R4, order, status, blockers. Missing specifications marked "not supplied" |
| Module integration (§5) | Verified by reading imports and by the end-to-end journey (§3). Services are reused; no calculation is duplicated |
| Patient journey (§6) | `tests/integration/test_patient_journey.py`: one test covering the full path with synthetic data |
| Safety (§7) | `tests/integration/test_release_safety.py`; unreviewed illustrations off in production |
| Security (§8) | `docs/security/RELEASE_SECURITY_REVIEW.md`: 7 findings fixed (one High: production accepted model providers), 2 open, 1 accepted |
| Database (§9) | Migration tests extended to 0010–0012 and to data preservation; PostgreSQL 16 in container |
| Storage (§10) | Persistent encrypted store hardened (marker, permissions, free space, fsync, atomic key rotation, safe refusal) |
| Deployment (§11) | `Dockerfile`, `deploy/`, `render.yaml`, `/api/ready`, JSON logs, gunicorn timeouts. **Not deployed live** |
| Backup and DR (§12) | `tools/backup.py`; tested on SQLite, PostgreSQL and in the container |
| Frontend (§13) | Routes, themes, large text, keyboard and axe checks; 2 accessibility defects fixed |
| Performance and failures (§14) | Measured (§8); failure behaviour tested (§7) |
| Regression (§15) | `docs/quality/R1_RELEASE_ACCEPTANCE.md` §2 |

## 2. Repository state verified on 2026-12-17

| PR | Phase | Head | CI | Reviews |
|---|---|---|---|---|
| #1 | 0–1 Foundation | 4a2e4e4 | success | 0 |
| #2 | 2 Lab intelligence | 58080a5 | success | 0 |
| #3 | 3 Medical RAG | 5239c4f | success | 0 |
| #4 | 4 Lab interpretation | 2be8a8f | success | 0 |
| #5 | 5 Vital Score | 54b6470 | success | 0 |
| #6 | 6 Health risk | 5d494ce | success | 0 |
| #7 | 7 Programs | a1ac595 | success | 0 |
| #8 | 8 Knowledge | 3e40573 | success | 0 |
| #9 | 8B Knowledge expansion | c1c44bb | success | 0 |
| #10 | 9 Health intelligence | ea459c6 | success | 0 |
| #11 | 9B Clinical validation | dfb20b5 | success | 0 |
| #12 | 10 VITA and design system | 51181ea | PR run success; one push run failed `tests/programs/test_api.py::test_health_data_is_encrypted_at_rest` (a timestamp could contain "6.1"; fixed in #13) | 0 |
| #13 | 11 VITA tools | c8b8624 | success | 0 |
| #14 | 12 UI/UX redesign | 75f72d1 | success (1271 passed, 1 skipped) | 0 |

All are open and `mergeable`; each branch is an ancestor of the next, so merging them in order has no conflicts.
`main` is at 497ef26. Migrations 0001–0012 form one linear Alembic chain.

**Controlled integration plan (for the owner).** Review and merge #1 → #14 in order, each into `main` after
the previous one (rebase not needed: the stack is linear), re-running CI on `main` after each merge. Then retarget
#15 to `main`. Shared history was not rewritten and no PR was merged during this phase.

Re-checked at final verification (2026-12-17): all 15 PRs open, `mergeable: true`, 0 reviews; `main` still 497ef26;
#15 head is the final commit recorded in §11. Practical points for the owner:

* **Merge method.** Use merge commits (or rebase-merge), **not squash**. Squashing #1 would give `main` a commit that
  #2's branch does not contain, and every later PR would then show the earlier phases' changes again and may conflict.
* **Retargeting.** After #N merges, change #N+1's base to `main` (GitHub does this automatically only if the merged
  branch is deleted). Its diff should then show only its own phase.
* **Migrations.** 0001–0012 run in order with `preventvital migrate` (the container entrypoint runs it). After each
  merge, `main` is at that phase's last migration; no migration depends on a later phase.
* **CI.** Each PR's CI ran on its own head. After each merge, let CI run on `main` before merging the next one;
  the `container` job exists only from #15.
* **Reviews.** Each PR needs the owner's review; #4–#7 and #11 also contain clinical governance code that a clinical
  reviewer should see, and #15 the deployment and backup code that the security reviewer should see.

## 3. Module integration

| Consumer | Reuses | How verified |
|---|---|---|
| Report summary, trends, VITA lab tools | `labs.service` confirmed observations and `interpretation.service` (Phase 4 range parsing) | Journey: summary range equals the printed text; corrected value used, raw kept |
| Vital Score, risks, programs | `labs.service`, `interpretation.engine`, `risk.engine` (programs reuse the risk evaluator) | Imports (`preventvital/programs/engine.py`, `service.py`); existing suites |
| VITA tools | `health.integration`, `score`, `risk`, `programs`, `knowledge.answer`, `assurance.gates` | `preventvital/vita/tools.py`; `tests/vita` |
| Frontend | Server statuses and parsed ranges only; range picture is placement, not classification | `BiomarkerRangeIndicator.tsx`; Phase 12 tests |
| Original MediBot | Unchanged; only its chat database path is now configurable (`MEDIBOT_DB_PATH`) so it can live on the persistent disk | `app.py`; journey (anonymous chat 200); outage test (chat works while the database is down) |

## 4. Patient journey (§6)

`test_complete_patient_journey` (synthetic user):
signed-out access (chat yes; labs and VITA 401) → register (role patient only) → sign out and in → consent history
empty, nothing preselected → upload refused before consent → grant storage and processing consent → upload →
`review_required` → edit metadata, correct LDL 138 → 140, confirm → raw `138 mg/dL` preserved, summary uses 140 and
the printed range text → second report → trend of two points with a notice that it is not an assessment → VITA
explains the latest report from confirmed values, records the source, answers an emergency with 112 first, refuses
a dose question, answers a general question with citations → clinician and administrator get no values; research
overview admin-only; another patient gets 404 → consent withdrawal stops uploads → account deletion: login fails,
reports, observations and encrypted files are gone.

## 5. Safety in production configuration (§7)

Forced: photo uploads off, unreviewed knowledge off, VITA model mode off, illustrations off, access log on.
Refused at start: VITA research mode, any knowledge model provider other than `none`, `MEDIBOT_USE_OLLAMA=1`,
`chroma-http`, relative storage path, invalid illustration policy. Emergency message → `emergency` with 112.
Vital Score, risks and programs: configuration unavailable. Program demo activation refused.

**Illustrations.** The 9 assets (`assets/illustrations/sources.json`: 6 × CC BY 3.0, 1 × CC BY-SA 3.0, 2 × public
domain; all anatomical, none clinically reviewed) are served only under `PREVENTVITAL_ILLUSTRATION_POLICY=research_labelled`
(development, testing, demonstrations) with the "not clinically reviewed" label. Production forces `off`: files
return 404 and the React components render nothing. The label is not a substitute for clinical review.

## 6. Database, storage and deployment

* PostgreSQL is the deployed database (`render.yaml`, container tests). SQLite remains for development and tests.
* Migration tests now cover the 0010–0012 tables, step downgrades 0012 → 0009 and back, and preservation of users,
  consents, reports, audit and sessions across that cycle (SQLite; PostgreSQL in the PostgreSQL test).
* Report store: `/data/lab_files`, 0700 directory, 0600 files, persistence marker with a random id, free-space floor
  (`PREVENTVITAL_LAB_STORAGE_MIN_FREE_BYTES`, default 256 MiB), fsync of file and directory, atomic rename.
  `StorageUnavailable` → 503 `storage_unavailable`, nothing saved, audit `error`. Stores from earlier releases (files
  but no marker) are adopted once at start; an empty directory is never adopted, so a wiped volume stays detectable.
* Readiness: `preventvital/ops.py` (codes in `docs/operations/DEPLOYMENT_RUNBOOK.md` §5).
* Container: `Dockerfile` (Ubuntu 24.04, non-root, Tesseract, pg_dump), `deploy/entrypoint.sh` (migrate, then
  gunicorn), `deploy/gunicorn.conf.py`. Render blueprint written, **not applied**.

## 7. Failure behaviour (§14)

| Failure | Behaviour | Evidence |
|---|---|---|
| Database down | JSON 503 with 112, no driver text; readiness `database_unreachable`; MediBot chat works | `test_database_outage_gives_safe_json_503`; container drill |
| Storage full / unwritable | 503 `storage_unavailable`, no row written | `test_full_storage_...`, `test_unwritable_storage_...` |
| Storage wiped or replaced | Readiness `storage_marker_missing` / `stored_files_missing` | tests; container with empty volume |
| Wrong data key | Readiness `data_key_mismatch` | test; container |
| Knowledge index failure | Knowledge degrades; MediBot unaffected | `tests/knowledge/test_api.py::test_index_failure_degrades_and_never_touches_medibot` |
| OCR failure | Report marked failed with a reason; nothing invented | `tests/labs/test_extraction.py` |
| Model provider failure or missing credentials | Deterministic fallback | `tests/vita/test_orchestrator.py` |
| Session expiry | Idle 30 min, absolute 12 h | `tests/foundation/test_auth.py::test_idle_and_absolute_timeouts` |
| Network loss to external services | Production calls no external service at request time (no models, no remote vector store) | Configuration refusal tests |

## 8. Performance (measured 2026-12-17)

Release-candidate image 0.13.0 R1-rc.1 in production mode, PostgreSQL 16 on the same host, 4 CPUs, one gunicorn
worker with 4 threads, loopback network, synthetic data, `tools/perf_probe.py` (nearest-rank p95). Raw output:
`docs/evaluation/phase13_performance.json`. These are **local measurements, not production capacity figures**.

| Operation | n | p50 | p95 | max |
|---|---|---|---|---|
| Text PDF upload + extraction | 3 | 212 ms | 507 ms | 507 ms |
| Scanned PDF upload + OCR (Tesseract) | 2 | 605 ms | 653 ms | 653 ms |
| Confirm report (6 observations) | 1 | 14 ms | — | — |
| `/api/health` | 20 | 1.4 ms | 1.6 ms | 1.9 ms |
| `/api/ready` | 20 | 6.2 ms | 8.7 ms | 165 ms (first call) |
| `/auth/me` | 20 | 4.1 ms | 5.2 ms | 5.8 ms |
| Reports list | 20 | 10.8 ms | 13.6 ms | 13.8 ms |
| Report summary | 20 | 53.5 ms | 73.3 ms | 469 ms (first call) |
| Trends / LDL trend | 20 | 6.7 / 6.0 ms | 8.0 / 7.0 ms | 8.2 ms |
| Vital Score (configuration unavailable in production) | 20 | 8.4 ms | 11.0 ms | 13.9 ms |
| Risks (configuration unavailable in production) | 20 | 7.5 ms | 8.7 ms | 8.8 ms |
| VITA status | 20 | 9.1 ms | 10.8 ms | 11.1 ms |
| SPA page HTML | 20 | 1.6 ms | 1.8 ms | 6.3 ms |
| Knowledge ask (abstains: no reviewed sources) | 20 | 7.4 ms | 9.5 ms | 14.4 ms |
| VITA personal explanation (refusal path in production) | 20 | 7.6 ms | 8.3 ms | 12.6 ms |
| VITA general education | 20 | 9.0 ms | 11.0 ms | 12.2 ms |
| Report summary, 8 threads × 20 requests | 160 | 515 ms | 569 ms | 621 ms |

Concurrent run: 15.6 requests/s, 0 errors. Worker memory rose from 255 to 473 MiB RSS and CPU time from 7.4 s to
24.6 s over the whole probe. Page loads in Chromium (signed out, loopback, development server): `/overview` 110 ms
cold (805 KB transferred), 22 ms warm median; `/labs` 61 ms cold; `/knowledge` 63 ms cold (706 KB).

Reading: request handling is fast; OCR and the per-report summary dominate. Under 8 concurrent clients the single
worker queues summary requests (about 0.5 s each). Several personal features are measured on their production
refusal or abstention path, so their cost with approved configurations is not known.

## 9. Frontend verification (§13)

Demo server, synthetic patient and administrator accounts, Chromium (Playwright):

* All 14 React routes and all 9 `/classic/*` routes load (HTTP 200) at 1366 px light and 390 px dark with large
  text; theme and large-text classes applied; no horizontal page scrolling; no JavaScript errors. The only console
  errors were expected 403s when a patient opens the staff pages (`/review`, `/research`), which show an access
  message.
* Keyboard (11 pages): "Skip to content" is the first Tab stop on every page and moves focus into `main`.
  **Fixed:** tab panels showed no focus indicator (the shared `TabsContent` removed the outline); 3 scrollable
  tables on mobile could not be reached by keyboard (axe `scrollable-region-focusable`). After the fixes every focus
  stop shows a visible indicator.
* axe-core 4.14.1, WCAG 2.0/2.1/2.2 A and AA rules: **0 violations** for patient (11 pages × 2 layouts), administrator
  (4 pages × 2 layouts) and signed-out visitor (3 pages).
* Not done: screen readers (none available), testing with assistive-technology users, `/classic/*` axe audit.

## 10. Not done in Phase 13 (by rule or for lack of means)

Live deployment; owner review and merge; independent security review; clinical approvals; usability study;
screen-reader testing; Phases 14–25. See `docs/quality/KNOWN_LIMITATIONS.md`.

## 11. Final verification and R1 qualification (2026-12-17)

Run on the final code of this branch. Raw results: `docs/evaluation/phase13_final_verification.json`. All data
synthetic; all databases disposable.

**Defects found and fixed during final verification**

| Found by | Defect | Fix and regression test |
|---|---|---|
| CI (`test` job) | Backup restore on CI failed: the runner's newer `pg_restore` did not match the PostgreSQL 16 server | Exact client-version policy in `tools/backup.py`; CI installs `postgresql-client-16` from the PostgreSQL apt repository (signature checking unchanged); `tests/integration/test_backup_postgres.py` |
| CI (`container` job) | Forced-HTTPS apt failed in a bare image without a CA bundle | HTTPS apt only when a build CA is supplied; apt signature verification unchanged |
| Review of rotation coverage | Key rotation re-encrypted only lab data and profiles; the other encrypted columns (clinical evaluations, health profile, VITA, assurance) kept the old key, so the old key could never be retired | `rotation_targets()` covers all 33 encrypted columns; `tests/integration/test_key_rotation.py` (coverage, full rotation, interrupted rotation, bad keys) |
| Review of backup validation | The post-restore data-key check sampled only lab observations | It now samples every encrypted column; rehearsal refuses to run without data keys |
| Browser patient journey | "How many milligrams of atorvastatin should I take?" missed the dosage pattern (abstained, no dose given, but no explicit refusal) | Pattern widened; `test_spelled_out_dosage_units_are_refused`, plus a false-positive guard (S13-12, HAZ-016) |
| Browser patient journey | Settings pointed to account pages that do not exist; data export does not exist | Text corrected (S13-13); limitation recorded |

**Readiness coverage (§6).** Tested failure codes: `database_unreachable`, `migrations_pending` (wrong revision),
`data_keys_missing`, `encryption_unavailable`, `storage_marker_missing`, `stored_files_missing`,
`storage_permissions_too_open`, `storage_low_space`, `storage_unreadable`, `data_key_mismatch` (wrong key and an
undecryptable file). `tests/integration/test_operations.py`.

**Container (final image `preventvital:r1-final`, built with the build-proxy configuration).** Runs as uid 10001
(`preventvital`); `/api/ready` 200 on PostgreSQL 16 at revision 0012 with version 0.13.0 / R1-rc.1; CSP, HSTS,
`nosniff`, `no-referrer` and `DENY` headers; illustrations 404; emergency chat reply contains 112; Tesseract 5.3.4;
React assets present; `/data` and `/data/lab_files` mode 0700 owned by the service user; backup rehearsal: 50
tables, 12,476 rows, 10 files, 156 encrypted values decrypted, 0 failed. The ordinary (no build CA) build is the
one CI's `container` job runs.

**Browser patient journey (`tools/browser/patient_journey.js`).** Fresh server and database; UI-driven from
registration to consent withdrawal; deletion through the API because no page exists. 42 of 42 checks passed,
covering: signed-out MediBot and public pages; registration without role choice; no preselected consent; upload,
correction (original 138 kept, corrected 140 shown), confirmation; summary counts against the server, every printed
range in full, donut, chart tables, explicit "no earlier report"; second report and trends without judgement words;
Simple and Detailed views; VITA with the latest report's exact values, records-used panel, emergency 112 first,
explicit dosage refusal; clinician and administrator cannot open the patient's report; research overview admin-only;
consent withdrawal stops access and VITA no longer uses the values; deletion completes and sign-in then fails;
MediBot still answers anonymously; no JavaScript errors.

**Governance (§11).** Existing tests already cover each requested case; none was added:
unapproved and expired or future configurations (`tests/score/test_api.py::test_unapproved_expired_and_future_configs_refused`,
same in `tests/risk`), synthetic configurations (`test_synthetic_never_scores_in_production`,
`test_production_rejects_synthetic_configurations`), retired (`test_new_approval_retires_previous`,
`test_draft_review_retire_lifecycle`), tampered (`test_tampered_approved_configuration_refused`,
`test_config_content_tamper_refused`, `test_tampered_or_incomplete_approved_rows_are_refused`), unauthorised
approval (`test_roles_enforced`, `test_rule_api_role_enforcement`, `test_gate_decisions_need_the_catalogue_role_and_attestation`),
self-approval (`test_no_configuration_may_approve_itself`, `test_clinician_cannot_approve_own_submission`,
`test_independent_gates_need_a_different_decider`), missing gates (`test_one_missing_gate_keeps_the_capability_refused`,
`test_every_runtime_gated_capability_is_refused_in_production`), no automatic approval
(`test_no_code_path_records_gate_decisions_automatically`), and no bypass through VITA tools (`tests/vita`). No
clinician approval was created.

**Performance (§13).** Not re-measured. The code changed after the rc.1 measurements (§8) only in the operator CLI
(rotation), the backup tool, one regular expression and one sentence of interface text; none is on a measured
request path. The §8 numbers stand for the same request paths; they are not throughput or scalability claims.

**Regression on the final code.** Python 1325 passed, 1 skipped, 0 failed (SQLite + PostgreSQL 16, 16 min 5 s);
real embeddings 3 passed; frontend clean, 20 passed; full table in `docs/quality/R1_RELEASE_ACCEPTANCE.md` §2a. The
earlier run (1303 passed, 1 skipped) was on code before final verification and is kept only for comparison.

