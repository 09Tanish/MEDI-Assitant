# Monitoring and incident response plan (DR-05)

> **Prepared by the developer. Nothing was deployed, bought or connected. No approval, no certification, no permission to deploy.**

Technical reference: [MONITORING.md](../MONITORING.md). Playbooks: [INCIDENT_RESPONSE.md](../INCIDENT_RESPONSE.md). Harm to people:
[safety incidents](../../safety/INCIDENT_RESPONSE.md).

**State: the software notices and sends. Nobody receives.** Delivery was tested with a program on the same machine. No outside service is connected and no person is named.

## 1. What is watched

| Area | Signals | New in Phase 17 |
|---|---|---|
| Service | `unreachable`, `not_ready`, `slow_answers` | `not_ready` names `recovery_in_progress` |
| Errors | `many_errors`; log lines with `request_id`, without health data | – |
| Database | `database_down`, connections in use, answer time | – |
| Resources | Memory, processor, threads, queue of reports; `storage_low_space` | – |
| Security | `sign_in_guessing`, `second_factor_guessing`, `record_probing`, `audit_log_changed`, `audit_seals_differ`, `keys_in_environment` | – |
| Clinical safety | – | **`safety_incident_waiting`**: a report of a person waits for more than one hour |
| Backups | – | **`backup_overdue`**, **`backup_not_verified`**, **`ledger_copy_overdue`** (26 hours), **`restore_not_rehearsed`** (35 days), **`ledger_missing`**, **`recovery_open`** |

**Not watched by the program:** certificate, domain, bill of the provider, size of the database, mail that arrives as spam, and whether answers are medically right. A second, outside
service must check the address and the heartbeat of the watcher.

## 2. Who has to do what

Every name is empty on purpose. **[SPEC]** A pilot or a public service without these people is not permitted.

| Role | Name | Task | At least |
|---|---|---|---|
| First on duty | *not named* | Answers alerts, stops the service when in doubt | Always one person, reachable |
| Second on duty | *not named* | When the first does not answer; second person for the emergency stop and the recovery | Always one other person |
| Clinical safety officer | *not named* | Judges harm; decides about clinical functions | Same day; for possible harm at once |
| Privacy contact | *not named* | Judges breaches, reports to authorities and people | Same day |
| Owner | – | Decides about public statements, money, end of the service | – |

## 3. Escalation (proposal)

| Level | Examples | First answer | If nobody answers |
|---|---|---|---|
| **1** | Emergency help does not answer; data of another person shown; `audit_log_changed`; reported harm | 15 minutes, day and night. **Stop first**, then search | After 15 minutes second person, after 30 minutes owner |
| **2** | `unreachable`, `database_down`, `not_ready`, `recovery_open`, `ledger_missing`, `safety_incident_waiting`, `backup_overdue` | 1 hour | After 2 hours second person |
| **3** | `slow_answers`, `worker_stopped`, `reports_waiting`, `ledger_copy_overdue`, `backup_not_verified` | Same working day | Next morning |
| **4** | `restore_not_rehearsed`, advisories without effect | One week | Weekly meeting |

Clocks of authorities in India run from the moment of notice: 6 hours (CERT-In), without delay and 72 hours (data protection). They have to be confirmed by a lawyer
(RG-B09) **[LEGAL]**. While an incident lasts, the page for faults tells people 112 and 14416.

**Clinical safety incident.** Person reports → alert after one hour without anybody looking → first on duty looks for danger *now* and stops the function when in doubt → safety officer judges →
record, correction with a test, another administrator starts it again. The reporter gets an answer. The program judges nothing.

## 4. Dashboard

One page on a second system (for example Prometheus with Grafana, or the provider's own). Source: `GET /api/metrics` with its token. **None was set up.**

| Panel | Numbers (`preventvital_…`) | Yellow | Red |
|---|---|---|---|
| Can it help now? | `/api/ready` of each instance; emergency test question each 5 minutes from outside | – | any failure |
| Alerts | `alert` by code | warning | error |
| Requests | `requests_active`, answers by status and time | 5% above 2.5 s | 5% errors |
| Database | `database_up`, `database_seconds`, `database_connections_in_use` | above 14 of 20 | down |
| Resources | `process_resident_memory_bytes`, `process_cpu_seconds_total` | 80% | 95% |
| Reports | `report_queue`, `report_queue_oldest_seconds` | 5 minutes | 30 minutes |
| Backups | alerts `backup_*`, `ledger_*`, `restore_not_rehearsed` | rehearsal | backup |

Limits are the developer's proposals. No panel shows names, questions or results.

## 5. Acceptance before a server has users

| # | Step | Done |
|---:|---|---|
| 1 | Both people on duty named, with holiday cover | No |
| 2 | `python deploy/watch.py --test` from another machine reaches both within 5 minutes, day and night | No |
| 3 | Outside check of address and heartbeat | No |
| 4 | Exercise: outage, breach, harmful answer, restore with this page | No |
| 5 | Contacts of CERT-In, data-protection board, host, clinical safety officer checked | No |
