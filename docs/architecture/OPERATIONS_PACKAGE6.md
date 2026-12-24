# Operations and simpler architecture (audit package 6): what changed and what was measured

Date: 2026-12-24. Branch `feature/preventvital-operations-architecture`, above package 5 (`2162615`). Not merged, not deployed. No release
gate, clinical text or emergency rule was changed. Everything was measured on one test machine with synthetic data.

## Result per finding

| Finding | Accepted when | Before | After | Verdict |
|---|---|---|---|---|
| AUD-07-002 capacity unknown (P1, blocks a release) | twice the agreed peak for 30 minutes on the real host | nothing measured | 20 requests per second, 5 × the *assumed* peak: 95% within 0.24 s, no failure, 40 s per level, test machine | **not met**: needs the owner's numbers and the host |
| AUD-07-004 nobody is told about a failure (P1, blocks a release) | a test alert reaches the person on duty in 5 minutes, one rehearsal recorded | log lines only | alert at a local receiver after 7 to 10 s; no person or real service | **not met**: needs named people and a destination |
| AUD-06-007 dependency advisories (P2) | 0 unreviewed, none past its review date | 9 in 3 packages, 123 packages | **1** in 1 package (Pillow, no fix exists), 64 packages | **partly met**: reviewed by the developer only |
| AUD-07-001 image too large (P2) | at most 1.5 GB with the semantic model, measured in CI | 1.65 GB of layers | **1.19 GB of layers**, a limit in CI | **met** by that measure, see below |
| AUD-01-011 a restart loses the chat (P2) | a conversation continues after a restart | lost | continues, for six hours after the last message | **met** |
| AUD-07-003 only one instance possible (P2) | two instances pass the journey, one stops without a failed request | shared files and memory | both serve the same chat, report and limits; 0 of 233 requests failed when one was stopped or killed | **met** on a test machine |
| AUD-06-010 keys in plain variables (P2) | keys never in plain variables, seal copied outside daily | variables only | wrapped key file, rotation, recovery key, seal copy: built and tested | **partly met**: no key service, second place or holder was chosen |
| AUD-01-005 pages that exist twice (P2) | 0, original MediBot excepted | 9 old pages next to the new ones | **0**; old addresses lead to the new pages | **met** |
| AUD-01-006 circular packages (P2) | 0 circular pairs, checked in CI | 26 | **0**, checked in CI | **met** |
| AUD-01-010 undocumented API (P2) | 100% of routes described, 0 hand-written answer types | 0 | **229 of 229** operations described; the pages' own types remain, but the build compares each with the description | **partly met** |
| AUD-01-008 approval rules in several copies (P3) | the rules exist once | five modules with their own copy | one module for the rules, one for the workflow | **met** |

"Met" is a developer's result, to be checked by somebody else. No finding is closed.

## What changed

* **Chats survive a restart.** Unsaved chats are kept encrypted in the database for six hours instead of in memory. Clearing or deleting a
  chat removes it at once. A record outside the database makes sure that a chat deleted after a backup stays deleted when that backup is
  restored (`preventvital/chatmemory/`, `preventvital/privacy/ledger.py`). The privacy notice says so. **[LEGAL]** six hours needs review.
* **Two instances.** Report files can lie encrypted in the database (`PREVENTVITAL_LAB_FILE_STORE=database`), so that every instance and
  worker reads them. Limits, sessions and jobs were shared already.
* **Smaller image.** ChromaDB is replaced by vectors in our own database, with exact instead of approximate search. This removed 59 packages
  and eight advisories. The final questions of Phase 19 give the same behaviour (176 of 183) with 77 instead of 76 of 93 sources found
  among the first four.
* **No more half-minute pauses.** The capacity test showed that the search built its word index for 27 s in front of waiting people. The
  index is now stored and loaded before an instance takes visitors. Scores are identical.
* **Monitoring.** A protected metrics page, a separate watcher and alerts with codes only: `docs/operations/MONITORING.md`.
* **Keys.** `docs/operations/KEY_MANAGEMENT.md`. The client for OpenBao or Vault was tested against a local imitation only.
* **One set of approval rules.** Exact content, expiry, retirement and level of a capability are decided in `preventvital/core/approvals.py`.
  The tests ask every place that shows medical content.
* **Nine old pages are gone** with their scripts and styles, about 3,400 lines. The original MediBot page is unchanged. The older extraction
  method for report photos stays: the comparison tests still use it, and removing it is not needed for this finding.
* **API.** `docs/api/openapi.json` is made from the code and from the answers of the whole test suite. Every test compares each answer with
  it. The comparison with the pages found 14 types that did not allow an empty value the server may send. One could have broken the
  trends page, and one copied "[object Object]" into a copied emergency answer; all are corrected.

## Before and after

| | Before (package 5) | After |
|---|---:|---:|
| 95% of answers within, 4 requests per second | 23.2 s | **0.21 s** |
| 95% of answers within, 20 requests per second | 25.4 s | **0.24 s** |
| Slowest answer, 20 requests per second | 33.9 s | **0.32 s** |
| Image, all layers unpacked | 1.65 GB | **1.19 GB** |
| Image, as `docker images` counts it (packed and unpacked together) | 2.23 GB | 1.66 GB |
| Download | 579 MB | 475 MB |
| Start until ready, median | 11.3 s | 10.4 s |
| Memory after the start | 353 MB | 445 MB (the search model is now loaded before the first visitor) |
| Python packages | 123 | 64 |

**Which size counts.** The audit wrote 2.05 GB, the figure of `docker images`, which adds the packed and the unpacked copy. By that figure the
image is 1.66 GB, above 1.5. CI checks the unpacked layers, which is the space that the image takes when it runs. The first CI
build of this package was 1.36 GB: with an open network the build also fetched word lists (about 170 MB) that the application could not read.
They are no longer fetched; the figures above were measured without them, before and after. Nothing that serves safety
was removed: the emergency model, the search model, the text recognition and all checks are in the image.

## Failures that were tried

Two instances behind a small load balancer, one worker, PostgreSQL, a watcher, a local receiver of alerts, and simulated people.

| Failure | Effect | Alert | Back |
|---|---|---|---|
| One instance stopped in an orderly way | 0 of 120 requests failed | 7.3 s | all clear after 9.6 s |
| One instance killed | 0 of 113 requests failed (the balancer repeats reading requests) | 9.1 s | new instance ready in 4.6 s |
| Report worker killed | the report waits | 30 s after the limit of 2 minutes | read 3.3 s after the restart |
| Database stopped | an emergency message is still answered; signed-in pages say "temporarily unavailable" | 10 s | normal 0.2 s after the return |

No name, address, value or question was found in the alerts or in 2,201 log lines. A real balancer may not repeat requests.
Numbers: `docs/evaluation/package6_operations.json`; tool: `tools/operations_experiment.py`; levels: `docs/operations/CAPACITY.md`.

## Open, and who is needed

* **Owner:** expected number of users, host, destination of alerts, people on duty, holders of the recovery key, a key service, a second place
  for the seal and the backups.
* **Independent reviewer:** the remaining advisory (`docs/security/DEPENDENCY_ADVISORIES.md`) and the encryption design.
* **Privacy review [LEGAL]:** unsaved chats for six hours.
* The database is still a single point of failure. Redundancy is a service of the host.
* An answer or field that no test produces is not in the API description. Replacing the pages' own types by generated ones remains.
* Unchanged from earlier packages: the three unmet targets of package 5, the lower NCD behaviour result, and every clinical gate.

## Checks

Full suite 2,843 tests; PostgreSQL 53; the production configuration in a browser (66 and 20 checks), the laboratory review in a browser, and
the accessibility check without a violation. Style, types, security scan, circular packages, API description, traceability, change control and
the audit register pass. The results of CI are in the pull request.
