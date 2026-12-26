# Monitoring and alerts

People, escalation and dashboard: [plan of Phase 17](phase17/MONITORING_AND_INCIDENT_PLAN.md).

Audit package 6, finding AUD-07-004. Code: `preventvital/operations/metrics.py`, `preventvital/operations/security_monitor.py`, `deploy/watch.py`. Tests:
`tests/integration/test_monitoring.py`. Measured results: `docs/evaluation/package6_operations.json`.

**State on 2026-12-24.** Failure detection, delivery and recovery were tested with a **local receiver**. No external service is connected
and **no person is named who would receive an alert**. The acceptance ("a test alert reaches the person on duty within 5 minutes") stays open. **[SPEC]**

## 1. Parts

| Part | What it does |
|---|---|
| `GET /api/health`, `GET /api/ready` | The process answers; the service can serve patients (`DEPLOYMENT_RUNBOOK.md` §5) |
| `GET /api/metrics` | Numbers in the Prometheus text format, for the holder of `PREVENTVITAL_METRICS_TOKEN`; 404 for everybody else |
| `python deploy/watch.py` | Asks every instance, decides, and tells a person: webhook, mail or both |
| `PREVENTVITAL_HEARTBEAT_URL` | Called by the watcher after each round. An outside service notices when these calls stop |

The watcher needs Python only. Run it on **another machine** than the service. The embedded one (`PREVENTVITAL_EMBEDDED_WORKER=1`) stops together with
the container and cannot report that.

## 2. Alerts

| Code | Meaning | First step |
|---|---|---|
| `unreachable` | An instance does not answer | Platform status, container log |
| `not_ready`, `database_down` | Answers, cannot serve patients. Emergency answers still work | `/api/ready` names the cause |
| `many_errors` | 5% or more server errors | Log lines with status 500 and their `request_id` |
| `slow_answers` | 5% or more answers above 2.5 s | Load, database, `CAPACITY.md` |
| `metrics_unreadable` | Wrong token or a broken page | Token of the watcher |
| `worker_stopped` | A report waits for two minutes and nobody reads reports | Restart the worker. Reports are not lost |
| `reports_waiting`, `worker_crashes` | Reports wait too long; the reader crashed often | Worker log, `OCR_DEPLOYMENT_REQUIREMENTS.md` |
| `maintenance_overdue`, `deletions_overdue` | Hourly work or a promised deletion did not happen | Run `flask --app app preventvital maintenance` |
| `audit_log_changed`, `audit_seals_differ`, `audit_seal_copies` | The audit log or a copy of its seals does not match | SEV-1: keep everything, `INCIDENT_RESPONSE.md` |
| `recovery_open` | A restored database is locked. Emergency answers work | [Recovery runbook](DISASTER_RECOVERY_RUNBOOK.md) |
| `ledger_missing` | The list of deletions is gone | Bring back the newest copy; same runbook |
| `backup_overdue`, `backup_not_verified`, `ledger_copy_overdue` | No backup, check or copy of the list in 26 hours (production) | Run it; find out why the schedule failed. A new server alerts until its first backup |
| `restore_not_rehearsed` | No restore was tried in 35 days (production) | `tools/backup.py rehearse` |
| `safety_incident_waiting` | A person reported harm or danger more than an hour ago and nobody looked | [Safety incidents](../safety/INCIDENT_RESPONSE.md), at once |
| `keys_in_environment` | Data keys are in a variable | `KEY_MANAGEMENT.md` §3 |
| `sign_in_guessing`, `second_factor_guessing`, `record_probing` | Somebody tries passwords, codes or other people's records | `INCIDENT_RESPONSE.md` |
| `account_mail_failing` | Nobody can register or recover an account | Mail service |

A problem is reported after two rounds (default 30 s apart), again every four hours, and once when it is over. An alert that could not be delivered is
tried again in every round. A worker that is lost **while reading** a report is noticed later, because its claim on that report ends after five minutes.
All limits are starting points of the developer **[SPEC]**.

## 3. Protection of patients

An alert holds a code, a fixed sentence and the address of the instance. Metrics hold counts by route pattern and status. Neither holds a name, an address,
a record number, a question or a result. The experiment searched all alerts and the log for the synthetic people it used and found none.

## 4. Test the path

```bash
python deploy/watch.py --test
```

Exit code 1 means that nobody could be reached. Do this after every change of the receiver and once a month, and record who received it and when. **[SPEC]**
