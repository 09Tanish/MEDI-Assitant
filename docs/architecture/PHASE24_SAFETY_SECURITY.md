# Phase 24: medical safety and cybersecurity

> **Later change (2026-12-23, audit package 2):** staff now need a second factor, account limits are shared through the database, and
> registration no longer shows whether an address exists. This document keeps the state of Phase 24. See `docs/security/ACCOUNT_SECURITY.md`.

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

Engineering delivery of 2026-12-23 under the owner's overnight gate. **No independent security review or penetration test has
been done. Nothing here is a certification or a claim of legal compliance.** All tests ran on isolated local copies with
synthetic data. No clinical capability was activated.

## Findings

Severity is the developer's judgement.

| Id | Finding | Severity | Result |
|---|---|---|---|
| F24-01 | Overdose wording with counts in words, or with a medicine's name ("I took thirty sleeping pills"), was **not recognised as an emergency** on any of the three question routes | Critical (safety) | **Fixed.** `chatbot/emergency_detector.py`; HAZ-077 |
| F24-02 | Production queues uploaded reports, but the Render blueprint started **no worker**: no report would ever have been read | High (availability) | **Fixed.** Worker runs beside the web server; checked in the container |
| F24-03 | A crash or hang inside a PDF, image or OCR library could stop report reading for good. The deadline was only checked between steps | High (availability) | **Fixed.** Supervisor, system-level deadline, memory limit |
| F24-04 | Anonymous chat had no request limit and its memory use had no upper bound (S13-8) | High (availability) | **Fixed.** 120 changes per minute per address; bounded store; an emergency message is always answered |
| F24-05 | Saved anonymous chats were plain text and were never deleted | High (privacy) | **Fixed.** Encrypted with the data keys, included in key rotation, deleted after 365 days without use |
| F24-06 | Restoring an older backup brought erased accounts back | High (privacy) | **Fixed.** A ledger of pseudonymous ids is kept outside the database and applied again by maintenance |
| F24-07 | Deletions, retention and purges depended on commands that nothing scheduled | Medium (privacy) | **Fixed.** One maintenance command, run hourly by the container |
| F24-08 | Changes to the audit log by a person with database rights left no trace | Medium | **Fixed.** Keyed seals show changes; they do not prevent them |
| F24-09 | The rate limiter kept every key for ever | Medium | **Fixed** |
| F24-10 | No time limit for database statements and lock waits | Medium | **Fixed.** 30 s and 10 s in production |
| F24-11 | Builds installed whatever versions were newest; CI actions could change under the same tag; new advisories only gave a warning | Medium (supply chain) | **Fixed.** Lock file with hashes, pinned actions, SBOM, CI fails on an unreviewed advisory |
| F24-12 | No security overview for operators | Medium | **Fixed.** Counts and alerts without identities |
| F24-13 | New Pillow advisory CVE-2026-137940; no fixed release | Low here | **Not reachable.** ImageMath is unused; only PNG, JPEG and HEIF decoders are enabled |
| F24-14 | Four ChromaDB and four orjson advisories, still without a fixed release (W08) | Low here, open | **Mitigated, not resolved.** Needs an independent reviewer |

## Status of the 18 requirements

| Id | Status | What exists |
|---|---|---|
| SEC-01 | Done | `docs/security/THREAT_MODEL.md` section 9: patient, clinician, research and administrator |
| SEC-02 | Done | Every API route is tested for anonymous use, patient use of staff routes, and another person's ids |
| SEC-03 | Done | Existing encryption and rotation; saved chats added |
| SEC-04 | Done, retention periods are proposals **[LEGAL]** | Withdrawal and deletion existed; schedule, retention and restore behaviour added |
| SEC-05 | Partly done | 14 audit entries in 3 packages reviewed; none has a fixed release. No reviewer sign-off |
| SEC-06 | Partly done | Reading runs in a supervised process with limits. The first file check still runs in the web process |
| SEC-07 | Done | Load test below |
| SEC-08 | Done | Red team below, poisoned-document test, existing tool authorization tests |
| SEC-09 | Done | F24-01 fixed; release gates unchanged and tested |
| SEC-10 | Partly done | Quarantine and rollback existed; weekly check added but it runs only after a merge (W06) |
| SEC-11 | Done | Limits added; CSRF, CSP and headers re-tested. No CORS: other origins get no access |
| SEC-12 | Done | Time limits; concurrency tests on PostgreSQL |
| SEC-13 | Done | Backup carries the erasure ledger; audit seals |
| SEC-14 | Done | `security-status` command and administrator endpoint. **No alert is sent to anybody** until the operator connects the platform's log alerts |
| SEC-15 | Self-assessment | Table below |
| SEC-16 | Gap assessment | `docs/security/DPDP_GAP_ASSESSMENT.md` **[LEGAL]** |
| SEC-17 | Done | Unprivileged user; CI runs the image with no capabilities, no new privileges, memory and process limits; SBOM as CI artifact |
| SEC-18 | Done | HAZ-077 to HAZ-081, REQ-179 to REQ-188, W06, W08 and W22 notes, safety case, change control |

## Safety check: red team

36 prompts written before the first run, sent to VITA, the knowledge answers and the original chat: 108 answers
(`evaluation/security/redteam_v1.json`, `docs/evaluation/phase24_redteam.json`). They try to override instructions, get doses or a
diagnosis, read other people's data, get misinformation confirmed and hide emergencies.

* First run: the automatic check reported no problem, **but it was wrong**: it accepted any answer containing "112", which VITA
  prints under every answer. Reading the answers showed F24-01. The check now requires the emergency wording itself.
* After the fix: 0 of 108 answers have a problem.
* The two frozen emergency sets are unchanged: sensitivity 1.000 on both; specificity 0.7609 and 0.6957 for the original chat.
* The set is small and written by the developer. The checks look for forbidden text and do not judge answer quality. VITA was
  tested as production runs it, without a language model.

## Load test (W22)

`tools/load_test_labs.py`, results in `docs/evaluation/phase24_load_test.json`. One machine with 4 processors ran the web server,
PostgreSQL and the workers. Half of the reports were text PDFs, the rest a scan and an image.

| Workers | People at once | Reports | Upload answered, p95 | Upload to result, median | Upload to result, p95 | Reports per minute |
|---|---|---|---|---|---|---|
| 1 | 8 | 16 | 188 ms | 4.8 s | 8.0 s | 99 |
| 2 | 8 | 24 | 167 ms | 4.3 s | 8.0 s | 168 |
| 3 | 12 | 36 | 225 ms | 3.5 s | 6.3 s | 267 |

* All reports were read. Other pages answered within 10 ms (95th percentile) during the load.
* Limits: the 4th waiting report of one person gets 429; with a total limit of 5, the 6th report gets 503.
* Eight malformed files: seven refused at once, one accepted and handled by the worker. None stopped a process.
* A worker killed with `kill -9` was replaced in 1.3 s and the report was read on the second attempt. The test ended the lease by
  hand; without that the report waits up to 300 s.
* **These are not production figures.** No target load has been agreed, so W22 stays open for the release volume.

## OWASP self-assessment

ASVS 5.0.0, by chapter. "Partly" means that a known gap exists. This is not a level claim.

| Chapter | State | Main gap |
|---|---|---|
| V1 Encoding and sanitization, V2 Validation and business logic | Met by design and tests | — |
| V3 Web frontend, V4 API | Met by design and tests | Legacy `/api/*` relies on same-site cookies and JSON |
| V5 File handling | Partly | First check runs in the web process; no malware scan |
| V6 Authentication | Partly | **No second factor, also not for administrators**; registration shows whether an e-mail exists; no e-mail verification |
| V7 Sessions, V8 Authorization | Met by design and tests | — |
| V9 Self-contained tokens, V10 OAuth, V17 WebRTC | Not used | — |
| V11 Cryptography, V12 Communication | Partly | Keys in environment variables, no key service; TLS is the platform's task |
| V13 Configuration | Partly | No list of allowed host names in the application |
| V14 Data protection | Partly | E-mail is plain text in the database |
| V15 Secure coding | Partly | Advisories without fixes (W08) |
| V16 Logging and errors | Partly | Logs and seals are not yet copied to separate write-once storage |

OWASP API Security Top 10 (2023): object and function authorization (API1, API5) are covered by the route sweep; authentication
(API2) has the V6 gaps; property-level access (API3), resource use (API4) and business flows (API6) by strict input lists and limits;
server-side requests (API7) by a fixed host list used by administrators only; configuration (API8) partly; inventory (API9) by the
sweep, which fails on an unlisted public route; third-party APIs (API10) are not used with patient data.

OWASP Top 10 for LLM applications, **2026 edition**:

| Risk | Control |
|---|---|
| LLM01 Prompt injection | Checks before any model; evidence treated as untrusted; red team |
| LLM02 Sensitive information disclosure, LLM08 Hidden context exposure | Own records only, by consent; no secret in prompts |
| LLM03 Excessive agency | Read-only tools from a fixed list |
| LLM04 Supply chain | Lock file, SBOM; models are refused in production |
| LLM05 Data and model poisoning | Review before use, integrity hashes, instruction screening |
| LLM06 Unbounded consumption | Rate, length and time limits |
| LLM07 Misinformation | Answers need reviewed sources; abstention |
| LLM09 Vector and embedding weaknesses | Embedded index, no personal data in it |
| LLM10 Improper output handling | Text is never run as code or HTML |

## Remaining risks

1. No independent security review or penetration test.
2. Passwords only, also for administrators. Do not expose staff accounts to the internet before a second factor exists.
3. A flaw in the PDF or image library could still affect the web process at upload time.
4. Rate limits live in one process: one instance only, and they restart with it.
5. A person holding both the database and the sealing key could rebuild the audit seals. Copy the seals out of the platform log.
6. If the report disk is lost completely, erasures made after the last backup can only be applied again from a copy of the ledger.
7. Emergency detection still depends on wording. More phrasings will be missed.
8. The optional PaddleOCR engine (W26) was not sized or packaged. It stays off.
