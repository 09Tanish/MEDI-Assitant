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
