# Phase 17: deployment readiness (R05)

**Date:** 2026-12-26. **Branch:** `feature/preventvital-phase17-deployment`, on top of [#41](https://github.com/09Tanish/MEDI-Assitant/pull/41) (`a77a8d8`).
**Authorization:** [`phase17_preparation_authorization_2026-12-26.json`](../../governance/phase17_preparation_authorization_2026-12-26.json).

> **Preparation and tests on isolated machines only. Nothing was deployed, bought, merged or published. No clinical, legal or regulatory approval. Not ready for patients.**

## 1. Answer

| Use | Ready? | What is missing |
|---|---|---|
| Research demonstration on one computer, invented people | **Yes** | Nothing for this purpose. Licence decision before giving it to others |
| Private staging on a server, invented people | **Technically prepared** | Decision of the owner, host, domain, mail service, somebody who operates it |
| Pilot with patients | **No** | 15 of 15 regulatory blockers open, 0 of 12 conditions met, nobody on duty, no outside security test, RB-1 open |
| Public service | **No** | The same and more |

Of 34 deployment requirements, 22 are built and tested by the developer. **None counts as ready for patients.** [Matrix](../operations/phase17/ACCEPTANCE_MATRIX.md).

## 2. What changed in the software

| Problem | Correction | Checked by |
|---|---|---|
| After a restore the service was open before deletions and withdrawals were done again | A restored database is **closed**, except for emergencies, until seven conditions hold and a second person opens it. If the state cannot be read, it stays closed | 22 tests on both databases; drill with real processes |
| Old passwords, second factors and removed staff rights came back after a restore | They are on the list outside the database and are taken away again; everybody is signed out | the same |
| The list of deletions existed only beside the service | Encrypted copies with a key of their own; an older or shortened list opens nothing | the same |
| 16 requests at once could stop the server for 30 seconds | Cause found and corrected; 30 at once now take at most 0.8 s without an error; emergency messages never wait for a place | `test_admission.py`, measurement |
| The image lacked 7 security updates of the system; nobody looked for them | Installed at the build; CI fails when one is missing | CI job `container` |
| No alarm for overdue backups or for reports of harm that nobody reads | 7 new alerts | `test_recovery_lock.py`, `test_monitoring.py` |
| No page when nothing runs | `deploy/maintenance.html` with 112 and 14416 | `test_phase17_plan.py` |
| The load tool had stopped working since #36 | Repaired | used for this report |

No medical text, emergency rule, threshold or release gate was changed. No new package. One migration (`0024`).

## 3. Results by area

| | Result | Document |
|---|---|---|
| DR-01 Architecture | Four environments, network, secrets, sizes. No real host tested | [Infrastructure](../operations/phase17/INFRASTRUCTURE.md) |
| DR-02 Recovery | Lock, steps, second storage. On the test machine from loss to open: 55 seconds of machine time; proposal for people: 4 hours, at most 24 hours of data lost, **not agreed** | [Runbook](../operations/DISASTER_RECOVERY_RUNBOOK.md) |
| DR-03 Security | 13 areas reviewed by the developer. **Independent penetration test still required, not done** | [Security](../operations/phase17/SECURITY_READINESS.md) |
| DR-04 Performance | Connections corrected; load, start, memory and growth measured on one machine. **PO-06 (import of the library) outstanding** | [Performance](../operations/phase17/PERFORMANCE.md) |
| DR-05 Monitoring | Alerts, roles, escalation, dashboard prepared. **Nobody receives an alert; no name was invented** | [Monitoring](../operations/phase17/MONITORING_AND_INCIDENT_PLAN.md) |
| DR-06 Release | 42 requests in 13 batches, then one merge. 0 reviewed. Signature, registry and list of system parts missing | [Strategy](../operations/phase17/INTEGRATION_AND_RELEASE.md) |
| DR-07 Clinical limits | Section 4 | – |
| DR-08 Costs | Per month: demonstration 0, staging about 30–50, pilot about 110–200, production about 280–950 US dollars, without people and outside tests, which cost more | [Hosting and costs](../operations/phase17/HOSTING_AND_COSTS.md) |
| DR-09 Acceptance | 34 requirements | [Matrix](../operations/phase17/ACCEPTANCE_MATRIX.md) |
| Next | Handover, not begun | [R06](../operations/phase17/R06_HANDOVER.md) |

## 4. Clinical limits, checked again (DR-07)

| Requirement | Result | Evidence |
|---|---|---|
| Unapproved medical content hidden | Holds in production | `test_content_release_policy.py`, container check `--locked` in CI |
| Unapproved predictions off | Holds: score, risk and heart calculation answer nothing without approval | `test_capability_access.py`, `tests/score`, `tests/risk`, `tests/cardio` |
| Nobody can join a pilot | Holds: production accepts only `off` | `tests/pilot`, `test_production_settings.py` |
| Emergency help reachable | Holds when stopped, locked after a restore, without database and when overloaded | `test_release_safety.py`, `test_recovery_lock.py`, `test_admission.py` |
| Clinical approval cannot be skipped | Holds in the tests; a restore leaves clinical functions stopped | `test_dual_review.py`, `test_access_control.py` |
| People keep their privacy rights | Holds when functions are locked. **Not while a restored database is closed** | `test_data_export.py`, `test_deletion.py`, `test_consent.py` |
| Invented data not taken for real | Marked, and refused by production | `test_demo.py`, `test_production_settings.py` |

**RB-01 stays open** (85 of 91 crisis statements recognised). **RB-02 and RB-03** are corrected and wait for an independent check. The checks above are the developer's own.

## 5. What stays open

* All 28 weaknesses, 83 hazards, 7 candidates, every unmet research target, PO-06 and all 15 regulatory blockers: **unchanged**.
* New known limitations 175 to 182. The most important: a version from before this phase does not know the lock; the names in a recovery are not checked; a provider's snapshot is not always noticed.
* Single deletions made before #41 are unknown after a restore. How long data and lists are kept is undecided **[LEGAL]**.
* Prices were read through a search service; the pages of the hosts could not be opened from here.
* The 12 packages of PreventVital 2.0 and the component research are kept in the [backlog](../product/PREVENTVITAL_2_UI_UX_RESEARCH.md) and were not begun.

## 6. What only the owner or others can do

| # | Decision or step | Who |
|---:|---|---|
| 1 | Name a clinical safety officer; ask for the opinion on medical-device status | Owner |
| 2 | Invite a second person with write access; protect `main`; begin the reviews | Owner, engineer |
| 3 | Decide whether staging is wanted now, and its budget | Owner |
| 4 | Agree limits for lost data and lost time | Owner, clinician |
| 5 | Name two people for duty before any server has users | Owner |
| 6 | Order a penetration test after staging exists | Owner |

**Recommendation:** 1 and 2 first. They cost no server and can change everything after them.

## 7. Verification

| Check | Result |
|---|---|
| Full regression, SQLite and PostgreSQL 16 | 3,159 passed, 4 skipped; one failed and two stopped with an error in the full run. Cause: a new test with too few settings, and an index without the commit date of a new evidence file. Corrected, and these three passed when run again |
| New tests | Recovery lock, admission of requests, register and papers of this phase |
| Style, types, web interface types, circular imports | No finding |
| Traceability, change control (`CHG-2026-048`), registers, API description, review folders | Current |
| Recovery drill, load, container start | [Measurements](../evaluation/phase17_operations.json). The load test was repeated because tests had run beside the first one; both are kept |
| Both CI workflows | On the page of the pull request. The first run failed in the job `container`: a new server without a backup now raises an alarm, and the old step expected none. The alarm is right; CI now demands it, makes the backup and the copy, and demands that it ends. A freshly built image lacked no security update |
| Demonstration on Windows | Failed in CI in most runs after the new limit for requests: the first visitor built the word index and held up everybody. Reproduced here with a cold index and a slowed server, corrected, 362 of 362 checks afterwards. A second, rare fault of the browser on that machine has no known cause (known limitation 182) ([details](../operations/phase17/PERFORMANCE.md)) |

Not checked: a real host, a provider's database or snapshot, a real mail or alert receiver, a phone, a person who follows the runbook.
