# A07: Performance, operations and interoperability

Baseline `f43e736`, 2026-12-23. Written by the agent that also built the system. Details, root causes and acceptance criteria of each finding: [FINDINGS.md](FINDINGS.md).

The A07 specification was not received. The scope is derived from the master authorization. Performance figures come from Phases 24 and
25 and were not measured again.

## Verdict

Recovery is well rehearsed for software that has never been deployed. What is missing is outside the code: a host, an expected number
of users, and a person who reacts to an alert.

## What is known

| Item | Figure | Limit |
|---|---|---|
| Pages and lists | 95% under 20 ms | One local machine, one request at a time |
| VITA question | 95% under 390 ms | Same; no language model |
| Reports, 1 worker, 8 people | 99 per minute; 95% done in 8.0 s | Synthetic reports, 4 processors |
| Reports, 3 workers, 12 people | 267 per minute; 95% done in 6.3 s | Same machine |
| Restore | Ready in 16 s | 3 people, 67 rows |
| Image | 2.05 GB: Python packages 1.19 GB, code and data 49 MB, system parts the rest | No semantic model included |

Capacity decision for the owner: expected people per day, reports in the busiest hour, languages, accepted downtime and budget.

## Findings

| ID | Priority | Finding | Effort |
|---|---|---|---|
| 07-002 | P1 (blocks release) | Capacity is unknown: no expected number of users is agreed and no real host was measured | M |
| 07-004 | P1 (blocks release) | Nobody would notice a fault: alerts are only written to a log, and no on-call or incident roles exist | M |
| 07-008 | P1 (blocks release) | The PDF library is under AGPL while the repository has no licence and the interface says "UNLICENSED" | M |
| 07-001 | P2 | The container image is 2.05 GB, much of it unused | M |
| 07-003 | P2 | One instance runs everything, so a fault or an update stops the service | L |
| 07-006 | P2 | Health data export passes basic FHIR checks but not the Indian profiles | L |
| 07-005 | P3 | The release label still says 0.13.0 R1-rc.1 | S |
| 07-007 | S | Backup, restore, key change and worker recovery were rehearsed on the release image | – |

## Existing records that stay open

W07, W13, W18 and W22.
