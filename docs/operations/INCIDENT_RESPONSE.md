# Operational incident response (Phase 13)

This runbook covers **technical and security incidents** in a deployment: outages, data loss, key compromise,
data exposure. Clinical **safety** incidents reported by users (missed emergency, incorrect information) follow
`docs/safety/INCIDENT_RESPONSE.md`. The two meet when an outage or a defect could have harmed someone.

**[SPEC]** No on-call rota, incident owner, regulator contact or user-notification process exists yet. The roles
below are placeholders that the organisation must fill before any deployment with real users.
**[LEGAL]** Breach notification duties (for example under the DPDP Act 2023 and its rules) must be confirmed by a
qualified reviewer. This document does not claim DPDP compliance.

## 1. Severity

| Level | Examples | First response |
|---|---|---|
| SEV-1 | Health data or keys exposed; data from one person shown to another; emergency signposting not working | Immediately: contain (§3), then notify the incident owner and the clinical safety lead |
| SEV-2 | Service unavailable; report storage lost; restore needed; login or consent broken | Within 1 hour: open an incident and follow the matching playbook |
| SEV-3 | Degraded performance; one feature failing safely (for example OCR errors, knowledge abstaining) | Next working day |

## 2. Signals

* `/api/ready` codes (`DEPLOYMENT_RUNBOOK.md` §5). The platform health check uses it, so a failing check is the
  first alarm.
* Alerts of the watcher, by webhook or mail: `MONITORING.md` §2 lists every code and the first step. **[SPEC]** Nobody is named to receive them.
* JSON access logs: 5xx rate, latency, `request_id`. Logs never contain report contents or personal details, so
  they can be shared with responders without widening exposure.
* Audit records (`audit_events`): logins, consent changes, report access by role, deletions, key rotation, storage
  errors (`lab.report.upload` with outcome `error` and code `storage_unavailable`).
* User reports through `/validation` (safety incidents).

## 3. Playbooks

**Database unreachable (`database_unreachable`).** Users get a plain 503 with "In an emergency call 112"; the
original MediBot chat keeps working (tested). Check the managed database status and connection limits. Do not
restart repeatedly against a database in recovery. If the data is lost, restore (`BACKUP_AND_RECOVERY.md`).

**Restored database (`recovery_in_progress`, `recovery_open`).** The server is closed on purpose and answers emergencies only. Follow the
[recovery runbook](DISASTER_RECOVERY_RUNBOOK.md); two people are needed. If nobody restored anything, treat it as SEV-1: somebody exchanged the database.

**Busy (`busy`, 503).** All places for requests were taken for 10 seconds. Nothing was changed and emergency messages go on. Look at load and slow requests (`CAPACITY.md`).

**Migrations pending (`migrations_pending`).** The code is newer than the database. Run
`flask --app app preventvital migrate` from one instance; do not let several instances race.

**Something harmful is shown, or nobody knows how far a fault reaches: stop the service first.** An administrator or clinician sends
`POST /api/v1/admin/service/suspension` with `{"action": "suspend", "reason": "…"}`. If that is impossible, set `PREVENTVITAL_SERVICE_SUSPENDED=1` and restart. Emergency help, accounts and
own records stay. Another administrator than the one who stopped it starts it again. Write no health information into the reason.

**Report storage missing, wiped or replaced (`storage_marker_missing`, `stored_files_missing`).** Stop traffic
(the health check already fails). Do **not** create a new marker by hand: that would hide the data loss. Find the
correct disk or restore the files from the latest bundle, then confirm readiness.

**Storage full (`storage_low_space`, uploads answer 503 `storage_unavailable`).** Nothing is saved on a failed
upload. Grow the disk; check for old temporary files (`.tmp-*`) left by crashes.

**Wrong data key (`data_key_mismatch`).** Put back the previous `PREVENTVITAL_DATA_KEYS` value. No data was
changed.

**Wrapping key or its service lost (the application does not start).** Open the key file with the recovery key (`KEY_MANAGEMENT.md` §5). No data is changed.

**The audit log or a copy of its seals does not match (`audit_log_changed`, `audit_seals_differ`; SEV-1).** Change nothing. Copy the database and the seal copies, and compare the first differing
seal to find the time. Find out who had access to the database since then.

**Reports are not read (`worker_stopped`, `reports_waiting`).** Restart the worker. Waiting reports are read by themselves. If one report stops it again and again, it is marked as failed after a few attempts.

**Suspected data key leak (SEV-1).** With a key file: `KEY_MANAGEMENT.md` §4. Otherwise generate a new key; set `PREVENTVITAL_DATA_KEYS=new,old`; run
`flask --app app preventvital rotate-encryption`; make and verify a new backup; remove the old key; destroy
bundles made before the rotation once the new backup is verified. Rotate `MEDIBOT_SECRET_KEY` too (this signs every
user out). Assess what was exposed with the audit log.

**Suspected account takeover or cross-account access (SEV-1).** Revoke sessions (password reset or rotate the
secret key), keep the audit log, and check `report access` events by user. Ownership checks return 404 for other
people's records (tested in `tests/integration/test_patient_journey.py`); a breach of that check is a code defect
and needs a fix plus a regression test before restoring service.

**Unapproved model or configuration found in production.** Production refuses to start with model providers,
research mode, Ollama or a remote vector store (`ConfigError`). If one is found running, that check was bypassed:
take the instance down and treat it as SEV-1 (HAZ-038).

**Dependency advisory affecting a deployed component.** Follow `docs/security/DEPENDENCY_ADVISORIES.md`.

## 4. After every SEV-1 or SEV-2

1. Timeline from logs and audit records (request ids, no personal data).
2. Root cause, and whether any person could have been harmed. If so, open a safety incident and inform the
   clinical safety lead.
3. Regression test for the cause; change-control record (`tools/change_control.py --record ...`).
4. Update the hazard register if a new hazard or a failed control was found.

## 5. Drills performed (synthetic, 2026-12-17)

PostgreSQL stopped and restarted under a running container; container started on an empty volume; container
started with a wrong data key; backup restored into a disposable database. Results:
`docs/operations/BACKUP_AND_RECOVERY.md` §5 and `DEPLOYMENT_RUNBOOK.md` §7. No drill has been run with real
responders.
