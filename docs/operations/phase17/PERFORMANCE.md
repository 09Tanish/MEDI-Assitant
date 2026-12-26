# Performance and scalability (DR-04)

> **Prepared by the developer. Nothing was deployed, bought or connected. No approval, no certification, no permission to deploy.**

**One test machine with 4 processors, PostgreSQL 16 and the load tool on it, invented people. This says nothing about a real host.** Data:
[`phase17_operations.json`](../../evaluation/phase17_operations.json). Tools: `tools/recovery_drill.py`, `tools/operations_experiment.py`.

## 1. Database connections: cause found and corrected

**Recorded problem** (known limitation 171): many requests at once ended in errors after 30 seconds.

**Cause, reproduced.** A request holds a connection for the person's session and needs a second one for a moment, for the request limits or the audit log.
15 connections existed. When 15 requests held one each, all of them waited for a second one that nobody could give back.

| Requests at the same moment | Before: errors | Before: slowest | After: errors | After: slowest | Connections used, after |
|---:|---:|---:|---:|---:|---:|
| 4 people | 0 | 0.04 s | 0 | 0.05 s | 8 |
| 8 people | 0 | 0.09 s | – | – | – |
| 16 people | 12 of 48 | **30.1 s** | 0 | 0.39 s | 13 |
| 30 people | 19 of 90 | **30.4 s** | 0 | 0.76 s | 13 |

**Correction** (`preventvital/core/admission.py`). A request first takes one of 7 places; the four chat addresses have 2 places of their own. 20 connections are enough for
two each and a reserve. Who finds no place within 10 seconds gets "The service is busy" with 112, and nothing was changed. An emergency message goes on
even without a place. Tests: `tests/integration/test_admission.py`.

**What the limit showed in CI.** On the slow Windows machine the demonstration refused requests. The first visitor after the setup built the word index of the library,
about 10 seconds, with a database transaction open. SQLite has one writer, so other requests waited and filled all places. The demonstration now loads the search before it
opens, as the release server does already. A refusal now writes a log line with the requests that hold the places. On SQLite one slow writer can still hold up everybody; PostgreSQL
is required on a server.

The release server with 4 threads could not reach this fault; a development server or `GUNICORN_THREADS` above 7 could. **Each process needs 20 connections of its
own**: two instances 40, plus worker and commands. A small managed database may allow fewer than 100.

## 2. Answers under load

| Asked per second | People | Instances | Requests | Failed | Half within | 95% within | 99% within | VITA, 95% | Memory of each web process | Connections |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 12 | 1 | 154 | 0 | 0.02 s | 0.21 s | 0.24 s | 0.26 s | 1174 MB | 9 |
| 8 | 24 | 1 | 306 | 0 | 0.01 s | 0.19 s | 0.22 s | 0.24 s | 1202 MB | 9 |
| 20 | 24 | 1 | 743 | 0 | 0.02 s | 0.21 s | 0.29 s | 0.34 s | 1202 MB | 10 |
| 20 | 24 | 2 | 737 | 0 | 0.02 s | 0.20 s | 0.26 s | 0.29 s | 1203 / 1138 MB | 13 |

Each level lasted 30 seconds. Reports were read within 2.9 s of the upload (text PDF of one page).

Compared with the measurement of audit package 6 on the same kind of machine: no slower beyond the usual spread. The slowest kind of request is still VITA, because it searches by meaning.

**Not measured:** a real host, 30 minutes, twice an *agreed* peak (AUD-07-002 stays open), a distant database, slow phones, reports with scanned pages under load.

## 3. Start, memory, size

| Container with a limit of 2 GB | Ready after | Memory at rest, all processes |
|---|---:|---:|
| Empty database | 29.7 s | 863 MB |
| Full library, new volume | 14.4 s | 653 MB |
| Full library, later start | 13.5 s | 657 MB |

The image has 1,199 MB unpacked (limit in CI: 1,500 MB). **A start takes a quarter to half a minute**: one instance alone cannot be exchanged without an interruption, and the host's health check needs
at least 60 seconds of patience.

An empty database needs its tables and first content, which takes longest. In the recovery drill the program was ready after 28 seconds on a new volume, because it builds the word index again.

## 4. Storage growth

| | Size |
|---|---:|
| Database with the whole library (1,163 documents, 21,739 passages) and 20 people | 87 MB |
| Backup of it, encrypted | 58 MB |
| Each invented person with some values, one report and chats | about 234 kB |
| Growth of the database during the load test (1,940 requests) | 84 to 101 MB |

A person who uses the service for a year was not simulated.

The library is most of the database today. The audit log grows with use and has no agreed end **[LEGAL]**. Alerts for a full volume exist (`storage_low_space`);
an alert for the size of the database has to come from the provider.

## 5. Browser

The built pages have 2.3 MB in total, including fonts; the main program is 451 kB (140 kB compressed) and the charts 326 kB, loaded only on pages with charts. Not measured on a phone or a
slow network. The original MediBot page is separate and small. Nothing was changed: no redesign.

## 6. Import of the medical library: PO-06 stays open

**Outstanding, not corrected in this phase.** With the search model the import had not ended after 19 minutes and shows no progress; without the model it takes 13 seconds;
on SQLite the database is locked meanwhile. It concerns the first installation and updates of the library, not visitors. Plan an installation for it, or restore a backup
that has the library. Record: [backlog](../../audit/PERFORMANCE_BACKLOG.md).

## 7. When it has to grow

| Sign | Step |
|---|---|
| `busy` answers or alert `slow_answers` | A second instance with reports in the database (runbook, section 9), not more threads |
| Reports wait | A second worker |
| Memory above 80% | 4 GB instead of 2 GB |
| Connections above 80% | Larger database, or a connection pooler. **Not tested with one** |
