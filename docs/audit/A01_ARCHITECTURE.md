# A01: Software architecture and engineering

Baseline `f43e736`, 2026-12-23. Written by the agent that also built the system. Details, root causes and acceptance criteria of each finding: [FINDINGS.md](FINDINGS.md).

## Verdict

PreventVital is one well-ordered application, not a set of loose parts. The laboratory path works from upload to deletion. Two
things weaken it most: patients talk to **two chat engines with different safety logic**, and **nothing has been reviewed or
merged**. The number of circular dependencies will make later changes slow.

## Architecture map

```mermaid
flowchart TB
  P[Person] --> R[React app, 20 pages]
  P --> C["/classic, 9 old pages"]
  P --> M[Original MediBot page]
  M --> OC["/api/chat: original engine, 78 entries"]
  R --> V["/api/v1: 203 routes"]
  C --> V
  V --> VITA[VITA and knowledge: 1,163 documents]
  V --> LAB[Lab reports: upload, OCR, review]
  V --> HP[Health profile]
  LAB --> DQ[Data quality]
  DQ --> ENG[Interpretation, score, risk, programs]
  HP --> CV[Cardiovascular estimate]
  LAB --> CV
  HP -. closed interface .-> ENG
  VITA --> OC
  GATE[Release gates and approvals] --> VITA & ENG & CV
  LAB --> W[Worker process]
  V --> DB[(PostgreSQL: 56 tables)]
  LAB --> FS[(Encrypted files on local disk)]
  VITA --> IX[(ChromaDB index on local disk)]
```

| Part | Size | Notes |
|---|---|---|
| Python | about 39,900 lines | knowledge 11,000; labs 5,000; VITA 2,700 |
| React app | 10,800 lines | types copied by hand from the server |
| Old pages and scripts | 3,800 lines | includes the original MediBot page, which stays |
| Tests | 20,200 lines | 2,166 passed in the last full run (Phase 25, not repeated) |
| Processes | web, worker, maintenance | one container; one web process |

## Do the modules really work together?

| Connection | Answer | Evidence |
|---|---|---|
| Upload to summary, trends, export, deletion | Yes | 66 of 66 browser checks on the release image |
| A conflict in the data reaches every engine | Yes | `test_phase20b_cross_module.py` |
| Health profile to cardiovascular estimate | Yes, but closed in production | `cardio/assessment.py` |
| Health profile to Vital Score, risk and programs | **No** | The interface refuses every request (01-007) |
| VITA to the original chat | One way; safety decisions differ | 01-004 |
| Release gates to the original chat | **No** | 02-003 |

## Strengths

* The database schema matches its migrations; only one foreign key has no index.
* Only 158 of 30,561 code lines are in blocks copied between files. BMI is calculated in one place.
* The API rejects unknown fields, checks CSRF tokens and has one error format for v1.
* The worker is supervised, and a killed worker is replaced in 1.3 seconds (Phase 24).

## Findings

| ID | Priority | Finding | Effort |
|---|---|---|---|
| 01-003 | P1 (blocks release) | All work sits in 27 stacked, unreviewed and unmerged pull requests; main is unprotected | L |
| 01-004 | P1 (blocks release) | Two chat engines answer patients with separate emergency, refusal and retrieval logic | M |
| 01-005 | P2 | Two complete interfaces and two extraction pipelines are kept | M |
| 01-006 | P2 | Packages depend on each other in circles: 26 pairs import each other, partly hidden by late imports | L |
| 01-007 | P2 | Vital Score, risk rules and program matching read laboratory values only; blood pressure, lifestyle and history never reach them | L |
| 01-009 | P2 | No style, complexity or Python type check runs in CI; two functions are far too complex | M |
| 01-010 | P2 | The 203 v1 routes have no machine-readable description, few lists have pages, and some errors are HTML | L |
| 01-011 | P2 | An anonymous conversation ends when the web process recycles, after about 1,000 requests from all users together | M |
| 01-012 | P2 | The browser journey is not part of CI, and one CI job takes 32 to 52 minutes | M |
| 01-008 | P3 | Five modules repeat the same approval machinery with their own tables, services, interfaces and commands | L |
| 01-001 | S | One modular monolith with little copied code and a schema that matches its migrations | – |
| 01-002 | S | The laboratory path works end to end, not only in isolated tests | – |

## Checks by topic

| Topic | Result |
|---|---|
| Frontend | Clear page structure; largest page 517 lines; main script 444 KB before compression. Weak point: the second interface |
| Backend | Services are separate from routes. 26 package pairs import each other |
| API | Consistent in v1. The original API returns text errors without a code |
| Database | Sound. SQLite in development, PostgreSQL 16 in CI and production |
| Duplicated calculations | None that give different results. Conversion factors stand in two files (04-006) |
| Errors | Safe messages; an outage returns JSON 503. One gap: HTML for a wrong method |
| Configuration | About 90 settings, checked in production. The default environment is development (06-005) |
| Workers | Leases, limits and retries are tested, also on PostgreSQL |
| Deployment | One container, one disk, one process (07-003) |
| Unnecessary complexity | ChromaDB for 21,739 passages; five copies of the approval pattern; two interfaces |

## Root causes

1. Phases were built on each other without a review in between. Each phase added a layer and rarely removed one.
2. "Keep the original chat unchanged" was applied to its safety logic too, not only to its answers and appearance.
3. State was placed in process memory and on local disk because one instance was enough for development.

## Recommended improvements

| Step | Change | Effort | Benefit |
|---|---|---|---|
| 1 | One safety service for both chats | M | Emergency fixes are made once |
| 2 | Sign-in limits and chat state out of memory | S to M | Limits hold; conversations survive |
| 3 | Review and merge in groups; protect `main` | L | A baseline that people have seen |
| 4 | Style and type checks; split the two largest functions | M | Faster, safer review |
| 5 | Remove `/classic` and the old extractor | M | 3,000 lines or so less to secure |
| 6 | Import rules in CI; OpenAPI and generated types | L | Changes stay local |
| 7 | One approval registry; replace ChromaDB | L | Less code, smaller image |

A split into microservices is **not** recommended. The size and the single team do not justify it.

## Not checked

Behaviour on a hosting platform, more than one web instance, and the code quality of generated assets.
