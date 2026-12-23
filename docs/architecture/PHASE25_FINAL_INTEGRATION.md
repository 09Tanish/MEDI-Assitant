# Phase 25: final engineering integration and release qualification

Delivered 2026-12-23 under the owner's overnight authorization. This is the last engineering phase of that authorization.

**Four different statements, kept apart:**

| Question | Answer |
|---|---|
| Is the engineering delivered? | **Yes**, for Phases 0–13 and 18–25, with the open points listed here |
| Is it ready to be integrated? | **Technically yes.** The whole stack merges without a conflict. The owner has authorized no merge and `main` has no branch protection |
| Has anybody independent validated it? | **No.** Every evaluation set was written by the developer. No clinician, security reviewer, screen-reader user or native speaker has tested it |
| Is it ready for patients? | **No.** There are no clinical approvals. All unapproved capabilities stay off in production |

Passing tests do not change the last two answers.

## Status of the 18 requirements

| Id | Status | Evidence |
|---|---|---|
| INT-01 Stack and migrations | Done | 25 lower pull requests merged one by one in a scratch clone: 25 of 25 without conflict, each result identical to that pull request's own files. 20 migrations in one chain, each with a downgrade |
| INT-02 Module integration | Done | Journey below; `tests/integration/test_phase20b_cross_module.py` (one conflict seen the same way by all modules) |
| INT-03 Patient journey | Done | In a browser against the release image: 66 of 66 checks |
| INT-04 Clinician and research workflows | Done for the software; **no real reviewer has used it** | Journey staff checks, `tests/assurance`, access sweep |
| INT-05 Interface | Partly done | axe on the release image: 56 scans, 0 violations, no sideways scrolling, 112 on every page. No human screen-reader test (W20), draft translations stay off (W05) |
| INT-06 Illustrations and citations | Done | Production shows no illustration, because none has been reviewed (W09) |
| INT-07 Emergency handling and gates | Done | Emergency first in VITA, knowledge and the original chat; gates closed in the release image |
| INT-08 Database, backup, keys | Done locally | Release drill below |
| INT-09 Workers, scheduler, recovery | Done locally | Worker kill and recovery (Phase 24), readiness failures, clean stop in 3 s. The weekly source check has never run on its schedule (W06) |
| INT-10 Performance | Measured, no target agreed | Table below |
| INT-11 Container | Done | Builds from hash-locked packages; runs without capabilities, 3 GB and 256 processes at most |
| INT-12 FHIR and ABDM | **Not conformant** | HL7 validator: base R4 0 errors, Indian ABDM profile 28 errors. No conformance claimed (W18) |
| INT-13 Evaluations | Consolidated | `docs/quality/SYSTEM_AUDIT_READINESS.md` |
| INT-14 Weaknesses and hazards | Reviewed, **none closed** | 28 weaknesses and 81 hazards. W27 and W28 have new evidence but stay open, as the owner's acceptance record lists them |
| INT-15 Integration plan | Updated | `docs/quality/INTEGRATION_PLAN.md` section 11. No merge performed |
| INT-16 Release configuration | Done | `docs/operations/DEPLOYMENT_RUNBOOK.md` section 9: release, rollback, cost |
| INT-17 Regression and CI | See the pull request | Local result below |
| INT-18 Audit package | Done | `docs/quality/SYSTEM_AUDIT_READINESS.md` |

## What integration testing found

| Finding | Result |
|---|---|
| In production VITA told people "You switched off personal context" and "consent needed", although the closed release gate was the reason. A person could have given consent for nothing | **Fixed.** The gate is now named first, then a missing consent, then the person's own switch. Every case is still refused |
| W27: a printed reference interval that could not be read (for example trimester ranges) was only a hint on text PDFs | **Fixed.** It must now be checked before saving, on every page type. No stratum is ever chosen |
| The Phase 13 browser journey no longer matched the required checks added in Phase 21 | **Updated**, and extended to all pages and to production gates |

No clinical capability was activated.

## Release drill

On the release image in production mode with PostgreSQL 16, three synthetic people and their reports:

1. New install ready in 6 s at revision `0020`.
2. Backup, verification and rehearsal: 59 tables, 67 rows; 66 encrypted values opened, 0 failed.
3. Database and disk deleted, then restored into new ones: 3 people, 3 reports and 18 values are back, service ready 16 s after the start.
4. Keys rotated (21 records, 3 files). The new key alone works. The old key alone is refused with `data_key_mismatch`.
5. Migrations down to `0014` and up to `0020` with data: the same rows.

Three small reports say little about recovery time with real volumes.

## Performance

Release image, 4 processors shared by client, server, worker and database. Not a capacity claim.

| Measure | Result |
|---|---|
| Single requests, 95th percentile | 2 to 17 ms |
| First VITA question / later ones, median (empty library in this container) | 387 ms / 11 ms |
| 8 people browsing while each uploads a report: reads, 95th percentile | 117 ms at 104 requests per second, no error |
| Same run: upload answered / result ready, 95th percentile | 170 ms / 2.1 s |
| Memory at rest / highest seen | 392 / 421 MiB with text PDFs; 656 MiB was seen after browser tests |
| Image size; shared JavaScript | 2.05 GB; 135 KB compressed (Phase 22) |

## Document reading in the release image (W28)

The 282 synthetic reports of the locked Phase 21B set were read again inside the image. **The set had been used before, so this
checks the environment. It is not a new independent result.**

| Measure | Phase 21B | Release image |
|---|---|---|
| Complete result found and correct | 1324 of 1656 (80.0%) | 1321 of 1656 (79.8%) |
| Whole report correct | 142 of 276 (51.4%) | 140 of 276 (50.7%) |
| Number correct | 1372 of 1431 (95.9%) | 1373 of 1432 (95.9%) |
| Results that need a check by the person | 1320 of 1560 (84.6%) | 1319 of 1559 (84.6%) |
| Wrong among results without a mandatory check | 12 of 351 (3.4%) | 1 of 311 (0.3%) |
| Accepted without any check and wrong | 0 of 240 | 0 of 240 |

The drop from 12 to 2 comes from the duplicate-page fix made after the Phase 21B run, which had not been measured on this set
before. The W27 change adds 30 required checks and leaves 1: a row that a scan reads twice. Half of the synthetic reports still
contain at least one error or gap, so the person's check remains essential. Libraries: Python 3.12.3, Tesseract 5.3.4, PyMuPDF 2.2, OpenCV 5.1.0.95.

Files: `docs/evaluation/phase25_release.json` (all figures above), `tools/browser/patient_journey.js`, `tools/perf_release.py`.

## Tests

Full local regression, with PostgreSQL 16: **2,166 passed, 4 skipped, 0 failed**. The first run also had 5 failures in record checks: the
records were being edited while it ran, and W27 and W28 had been given a status that the owner's acceptance record does not
allow. The records were corrected, no test was changed, and `tests/assurance` was run again.
Frontend: 59 component tests, type check, build and contrast check pass. CI results are in the pull request.

## Stop

Work stops here. Phases 14 to 17, system-wide optimization, clinical validation, a pilot and deployment have **not** been started
and need separate decisions.
