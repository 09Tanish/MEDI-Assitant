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

## Tests

`tests/knowledge/test_phase18b_governance.py` parses **real** saved responses from all three services (fixtures in
`tests/knowledge/fixtures/retraction/`), checks quarantine on retraction, that retractions can never be released,
that service outages are recorded as failures (not as "clean"), that the scheduler is reported as not configured,
and that corrections become review signals.

## To make monitoring continuous

An operator must schedule the command (for example a daily job), set `scheduler.configured` and `verified` in the
state file once the schedule has been observed to run, and route new findings to the review queue. Until then the
dashboard says "operator-run only".
