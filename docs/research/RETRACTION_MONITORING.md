# Retraction, withdrawal and correction monitoring (Phase 18B, I05)

Status: **implemented, run live once by an operator, technically verified.** **No scheduler is configured or
verified**, so this is not continuous monitoring.

## Services

`preventvital/knowledge/retraction_monitor.py` checks every register record with a PMID or DOI against three
independent bibliographic services (metadata only; hosts allow-listed):

| Service | What is read |
|---|---|
| PubMed E-utilities (efetch XML, batches of up to 100 PMIDs) | PublicationType "Retracted Publication"; CommentsCorrections RetractionIn, PartialRetractionIn, ExpressionOfConcernIn, ErratumIn, UpdateIn |
| Crossref REST `/works/{doi}` | `updated-by` notices (retraction, withdrawal, correction, expression of concern). Crossref serves the Retraction Watch database through this field (source `retraction-watch`), so this is also the Retraction Watch channel. |
| Europe PMC REST (core result) | pubTypeList "Retracted Publication"; commentCorrectionList retraction / expression of concern / erratum / update |

Live runs pause 0.3 s between per-record requests and retry a failed request once, because Crossref's public pool
answers bursts with HTTP 429. A request that still fails is recorded as a failure for that service and is never read
as "no notice found".

## Policy

| Signal | Action |
|---|---|
| Retraction (any service) | quarantine `retracted`: excluded from retrieval at once; **never** re-admitted, and snapshots containing it cannot be activated |
| Withdrawal | quarantine `withdrawn_by_publisher`: excluded |
| Expression of concern | quarantine `expression_of_concern`: excluded until a clinical review releases it |
| Correction, erratum, update | **review signal**, not quarantine: a correction usually fixes a detail and the source stays retrievable; the reviewer checks whether the corrected detail is one we cite. Corrections dated before our acquisition are marked `correction predates acquisition` (we acquired the corrected version) |

## Operator command

```bash
PYTHONPATH=. python tools/evidence_intelligence.py retraction-monitor
```

State and history: `knowledge/lifecycle/retraction_monitor_state.json` (one history entry per run). The research
admin dashboard shows the last run, services that failed, findings and the scheduler status.

## Live run (2026-12-18)

| | Value |
|---|---|
| Targets | 111 register records (110 with DOI, 111 with PMID) |
| PubMed | 2 of 2 batch requests succeeded |
| Crossref | 108 of 110 succeeded; 2 failed after retry (recorded) |
| Europe PMC | 111 of 111 succeeded |
| Retractions, withdrawals, expressions of concern | **0** |
| Corrections (review signals) | 12 (5 predate acquisition) |
| Quarantined by this run | 0 |

The first live run on the same day had 12 Crossref failures (HTTP 429); that led to the pause-and-retry change above.
Both runs are in the state history.

## Scheduler tick run (2026-12-20, forced)

`tools/evidence_intelligence.py retraction-schedule --force` was run once by an engineer after the Phase 18C
acquisition. It is a manual tick, not a deployed schedule.

* 149 records checked (148 with DOI, 149 with PMID). Crossref 148/148, Europe PMC 149/149, PubMed 2/2; no service
  failures and no alerts.
* **0 retractions**, 0 quarantines; quarantine verification `ok`.
* 13 correction signals (12 known before), all `review_signal`. The new one is the correction notice for the Indian
  urological-cancer consensus (PMID 39539560, doi 10.1002/bco2.440, Phase 18C). It predates acquisition; a reviewer
  should confirm the acquired PMC text includes the correction.

## Tests

`tests/knowledge/test_phase18b_governance.py` parses **real** saved responses from all three services (fixtures in
`tests/knowledge/fixtures/retraction/`), checks quarantine on retraction, that retractions can never be released,
that service outages are recorded as failures (not as "clean"), that the scheduler is reported as not configured,
and that corrections become review signals.

## Scheduler (Phase 18C)

`preventvital/knowledge/retraction_schedule.py` turns the manual check into something a scheduler can run safely:

- **Due check.** `tools/evidence_intelligence.py retraction-schedule` can be invoked often (for example hourly). It runs
  the check only when the last run is older than `--interval-days` (default 7), unless `--force` is given.
- **Lock.** A lock file (`knowledge/lifecycle/.retraction_monitor.lock`, created atomically) stops two ticks from
  running at once. A lock older than 6 hours is treated as abandoned and taken over.
- **Failure alerts.** Alerts are appended to `knowledge/lifecycle/retraction_alerts.json` and logged under the event
  `knowledge.retraction_monitor.alert`. Errors are `run_failed`, `service_unavailable` (every service failed),
  `quarantine_verification_failed` and `monitoring_overdue` (no run for more than twice the interval). Warnings are
  `service_partial_failure` and `quarantine_applied`. Alerts stay open until acknowledged with an actor and a note.
- **Quarantine verification.** After every run, each active quarantine entry is checked to be ineligible for
  retrieval in the current eligibility state, each retraction finding is checked to have an active quarantine entry,
  and no retraction may have been released.
- **Exit status.** The command exits 1 when there is an open error alert or monitoring is overdue, so a cron wrapper
  or monitoring system can page someone.

Example crontab entry (operator-owned; not installed by this repository):

```
# m h dom mon dow  command
17 * * * *  cd /srv/preventvital && FLASK_APP=app.py venv/bin/python tools/evidence_intelligence.py retraction-schedule \
              --interval-days 7 || /usr/local/bin/notify-oncall "PreventVital retraction monitor alert"
```

`retraction-schedule --status` prints the scheduler block, open alerts and whether the check is due or overdue.

## To make monitoring continuous

The scheduler code does not make monitoring continuous by itself. An operator must:

1. install a schedule like the one above in the deployment;
2. observe it run;
3. record that with `retraction_schedule.record_schedule(description=..., seen_running_on=..., actor=...)`. This is the
   only code path that sets `scheduler.configured` and `verified` to true; a tick never sets them;
4. route open alerts and new findings to the review queue.

Until then the dashboard says that no deployed schedule has been recorded as seen running, and KNOWN_LIMITATIONS item
31 stays open. **As of Phase 18C no schedule has been deployed or recorded.**
