# Workload and capacity

Audit package 6, finding AUD-07-002. Tool: `tools/operations_experiment.py`. Results: `docs/evaluation/package6_operations.json`.

**Measured on 2026-12-24 on one 4-CPU test machine** with synthetic people and reports, PostgreSQL 16 and the load tool on the same machine.
**No real host was measured** and the owner has not agreed a number of users, so the acceptance (twice the agreed peak for 30 minutes on the chosen host)
is **not met**. The levels ran 40 seconds each, not 30 minutes.

## 1. Assumptions, to be confirmed by the owner **[SPEC]**

| Assumption | Value | Why |
|---|---|---|
| Registered people | about 1,000 | A first pilot; no launch plan exists |
| At the busiest moment | 12 people, 4 requests per second, 3 reports within 40 s | 1% of them at the same time, one action every 3 s |
| Test levels | the peak, 2 times (24 people, 8 per second), 5 times (20 per second) | The acceptance asks for twice the peak |
| What people do | 22% MediBot, 26% read their records, 17% pages, 18% session checks, 10% VITA, 7% new readings | A mix chosen by the developer, not observed |

## 2. Result

One web instance with 4 threads and one report worker. "95% within" is over all answers.

| Level | Before: 95% within / slowest | After: 95% within / slowest | After: CPU cores, memory of the web process | Reports read, 95% within |
|---|---|---|---|---|
| Peak, 4 per second | 23.2 s / 31.5 s | **0.21 s / 0.30 s** | 0.11 cores, 1.1 GB | 2.3 s |
| 2 × peak, 8 per second | 0.20 s / 0.25 s | **0.24 s / 0.32 s** | 0.24 cores, 1.2 GB | 2.5 s |
| 5 × peak, 20 per second | 25.4 s / 33.9 s | **0.24 s / 0.32 s** | 0.59 cores, 1.2 GB | 2.9 s |
| 5 × peak, two instances | 0.27 s / 29.3 s | **0.22 s / 0.27 s** | 0.30 + 0.28 cores, 1.2 + 1.2 GB | 2.5 s |

No answer failed (server error, lost connection or no answer) at any level, before or after. About 3% of the answers were "not allowed" (403): the synthetic people
had not given the consent for one page. The tool gives it since then.

**The cause of the slow answers.** The word index of the knowledge search took about 27 seconds to build for 21,739 passages. It was built when the first person
asked, and again after every restart of the web process (every 1,000 requests), while everyone else waited. Now it is built once, kept on disk, loaded in under a
second, and loaded *before* an instance takes visitors. If it has to be built during use, one request builds it and the others get "please try again in a minute"
after 3 seconds. Emergency messages do not need it.

## 3. What limits the service

* **Memory:** about 1.2 GB per web process with the full library loaded, plus the report worker. The 2 GB plan in `render.yaml` holds one web process and one worker, not two.
* **VITA** is the slowest request (0.24 s in the middle), because it searches by meaning on the processor.
* **Database:** 0.09 cores and 10 connections at 20 requests per second. It is not the limit.
* **Reports:** one worker, one report after the other. Scans take longer than the text reports used here: see `OCR_DEPLOYMENT_REQUIREMENTS.md`.

## 4. On the real host

1. Agree the numbers of section 1. Fill the library, or give the tool a copy: `--knowledge FILE`.
2. Run the tool against an **isolated** installation on the same plan, never against one with real people. It refuses a database that is not local.
3. Use `--seconds 1800` for the 30 minutes and compare: 95% of pages under 0.5 s, 95% of reports under 30 s, no error.
