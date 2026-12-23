# Release security review: Phase 13 research MVP (R1 candidate)

> **Later change (2026-12-23, audit package 2):** S13-9 (limits in process memory) no longer applies to accounts, and staff need a second
> factor. The review below keeps its original wording. See `ACCOUNT_SECURITY.md`.

Date: 2026-12-17. Reviewer: the development agent. **This is a developer self-review, not an independent security
assessment or a penetration test.** It does not certify the system as secure, and it is not evidence of DPDP Act
compliance. **[SPEC]** An independent security reviewer must sign the `security_review` release gate before any
release to real users.

Method: code reading of each area, the automated tests named below, `bandit`, `pip-audit`, `npm audit`, a
secret-pattern search of the changed files, and checks against the release-candidate container in production mode.

## 1. Findings

| # | Area | Finding | Severity (developer estimate) | Status |
|---|---|---|---|---|
| S13-1 | Model configuration | Production accepted `PREVENTVITAL_KNOWLEDGE_LLM_PROVIDER=hosted`, `ollama` or `mock`, and `MEDIBOT_USE_OLLAMA=1`. Only `local` was refused. An operator could have enabled unapproved, unevaluated model output, and the hosted provider would have sent question text to a third party | High | **Fixed.** `validate_config` refuses any provider other than `none` and refuses `MEDIBOT_USE_OLLAMA=1` (`test_production_refuses_unapproved_or_unsafe_configuration`) |
| S13-2 | Storage | A relative `PREVENTVITAL_LAB_STORAGE_DIR` would resolve inside the container's ephemeral disk | Medium | **Fixed.** Refused in production |
| S13-3 | Storage | A new or wiped volume attached to an existing database was not detected; readiness said ready | Medium | **Fixed.** Persistence marker, stored-file sampling and data-key check in `/api/ready` |
| S13-4 | Error handling | Database errors produced an unhandled 500 (HTML in production, no emergency route) | Low | **Fixed.** JSON 503 `service_unavailable` with 112; no driver details (`test_database_outage_gives_safe_json_503`) |
| S13-5 | Illustrations | Unreviewed third-party anatomical illustrations would have been served in production | Medium (safety and licence) | **Fixed.** Production forces `ILLUSTRATION_POLICY=off`: files return 404 and the UI hides them |
| S13-6 | Key rotation | Report files were re-encrypted in place; a crash during rotation could corrupt a file | Low | **Fixed.** Atomic temp-file write + rename |
| S13-7 | Backups | No backup or restore tooling existed | Medium | **Fixed.** `tools/backup.py` (encrypted, separate key, verified restore) |
| S13-8 | Original MediBot chat | `/api/chat` (anonymous, by design) has no application-level rate limit. The original chatbot was intentionally left unchanged | Medium (abuse / cost of CPU) | **Open.** Mitigate with the hosting platform's rate limiting or a WAF; an application limit would change the original chatbot and needs owner approval |
| S13-9 | Rate limiting | Limits are kept in process memory. They reset on restart and are not shared between instances | Low with one instance | **Accepted for R1** with `WEB_CONCURRENCY=1` and one instance. A shared store is required before scaling out |
| S13-10 | Dependencies | chromadb (4 advisories) and orjson (4 advisories) without fixed releases | See §4 | **Open, mitigated** (embedded store only) |
| S13-11 | Dev-only code | Bandit medium findings: `urlopen` with operator-configured URLs (`chatbot/llm_adapter.py`, `knowledge/llm.py`), Hugging Face downloads without a pinned revision (`knowledge/llm.py`), `ElementTree.fromstring` on PubMed/PMC XML (`knowledge/corpus.py`) | Low in production | Model paths cannot start in production (S13-1). XML parsing runs only in administrator corpus acquisition, not in request handling; Python's expat blocks external entities and entity-expansion attacks. Pin revisions before any model is approved |
| S13-12 | Medication safety (found by the browser patient journey, final verification) | "How many milligrams of atorvastatin should I take?" was not caught by the dosage pattern: the phrase between "how many" and "take" was longer than its 30-character window. VITA and the knowledge endpoint gave the general abstention ("I won't guess… ask a qualified healthcare professional"), so **no dose was given**, but the explicit dosage refusal did not appear | Medium (safety control gap) | **Fixed.** `chatbot/engine.py` `_DOSAGE` also matches "how much/many" directly followed by a dose unit (milligrams, micrograms, millilitres, mcg, mg, ml, drops, puffs, units of insulin). Regression tests: `test_spelled_out_dosage_units_are_refused` (MediBot and knowledge endpoint) and `test_quantity_questions_without_a_dose_are_not_refused_as_dosage` (e.g. "units of alcohol" stays answerable). Frozen emergency and claim-verification results unchanged. Pattern coverage of other phrasings is not proven |
| S13-13 | Privacy UI accuracy | Settings said "Account deletion, data export and consent history are on the existing account pages". No such pages exist; data export does not exist at all | Low (misleading privacy information) | **Fixed (text).** The page now says account deletion is available through the account service but has no page in this version, and that data export is not available yet. Recorded in `KNOWN_LIMITATIONS.md`; building those pages is new work outside Phase 13 |
| S13-14 | Key rotation coverage (final verification) | `rotate-encryption` re-encrypted profiles, lab columns and files only. Interpretations, Vital Score snapshots, risk and program records, the health profile, VITA conversations and assurance records kept the old key, so a compromised key could not be retired without losing them | Medium | **Fixed.** `rotation_targets()` lists every encrypted column; a test fails if a new encrypted column is not covered; full and interrupted rotation tested (`tests/integration/test_key_rotation.py`) |
| S13-15 | Backup validation (final verification) | The post-restore data-key check sampled only lab observations; a restore whose other encrypted data could not be opened would pass | Low | **Fixed.** Samples every encrypted column; `rehearse` requires the data keys |

No High finding remains open.

## 2. Area review

| Area | What was checked | Evidence |
|---|---|---|
| Authentication | Argon2id hashes; 12-character minimum; login, registration, reset and re-authentication rate limits; generic reset answers (no account enumeration) | `tests/foundation/test_auth.py` |
| Session revocation | Server-side sessions; logout revokes; password change revokes other sessions; idle 30 min and absolute 12 h timeouts; account deletion ends sessions | `test_logout_revokes_server_side_session`, `test_password_change_requires_current_and_revokes_other_sessions`, `test_idle_and_absolute_timeouts`, patient journey |
| CSRF / Origin | Synchronizer token on state-changing API calls; cross-origin `Origin` rejected; `SameSite=Lax`, `Secure` and `HttpOnly` cookies in production | `preventvital/core/security.py`, `tests/foundation/test_security_and_regression.py` |
| CORS | No `Access-Control-*` headers are emitted anywhere (search of `preventvital` and `app.py`) | Code search |
| Security headers | CSP without `unsafe-inline` scripts (nonce for styles), `frame-ancestors 'none'`, HSTS, `nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, COOP | Container check 2026-12-17 |
| HTTPS | Redirect to HTTPS in production except `/api/health` and `/api/ready` (platform probes); `TRUSTED_PROXY_COUNT=1` so `X-Forwarded-Proto` is honoured only from the proxy | `preventvital/core/security.py` |
| Roles | Public registration always creates `patient`; clinician and administrator only by CLI or administrator | Patient journey (`roles == ["patient"]`), `tests/foundation` |
| Record isolation | Another user's report: 404 without data; staff without a consent relationship: 403/404, no values | `test_complete_patient_journey` |
| Consent | Nothing preselected; upload refused before consent; withdrawing consent stops processing; employer sharing not offered | Patient journey; `tests/foundation` consent tests |
| Uploads | 20 MB limit; type by content (PDF; photos refused in production with 415); files encrypted at rest; original values never overwritten (corrections stored separately) | `tests/labs`, `test_photo_upload_is_refused_in_production`, patient journey (raw `138` kept after correction to `140`) |
| SVG sanitiser | Scripts, handlers, external references, DOCTYPE/ENTITY, foreign content and animation removed; served same-origin | `tests/test_illustrations.py` |
| Prompt injection | VITA tools are server-side, user-scoped and schema-validated; the model cannot choose another user's ID; verifier checks facts against tool results. In production no model runs at all | `tests/vita` (Phase 11) |
| Source poisoning | Knowledge sources are imported `pending_review`; only administrators ingest; production answers only from reviewed sources (none yet, so it abstains) | `tests/knowledge`; container `import-corpus` (851 sources, all pending review) |
| SSRF | No user-supplied URL is fetched. Model endpoints are operator configuration and refused in production. Corpus acquisition is an administrator CLI with an allow-list of hosts | Code review |
| Logging | Access and JSON logs hold method, route pattern, status, duration and request id only | `test_access_log_and_json_format_hold_no_personal_data` |
| Secrets | Environment variables only; production refuses the development key; `render.yaml` marks secrets `sync: false`; image contains no keys or build certificate; pattern search of all changed files found no keys, tokens or credential URLs | `tests/foundation/test_phase10_hardening.py`, container inspection |
| Backups | Encrypted with a separate key; checksums; owner-only files; restore refuses non-empty targets | `tests/integration/test_operations.py` |
| Container | Runs as uid 10001; `/data` mode 0700; `umask 077`; HEALTHCHECK; Tesseract and pg_dump from Ubuntu 24.04 packages | `Dockerfile`, `deploy/entrypoint.sh` |

## 3. Scans (2026-12-17)

| Tool | Scope | Result |
|---|---|---|
| bandit (CI form: `-lll`, high severity) | `preventvital`, `chatbot`, `app.py`, `tools/backup.py` | 0 findings |
| bandit (`-ll`, medium and above) | same | 5 medium findings, all in S13-11 |
| pip-audit | `requirements.txt` | 9 entries = 8 distinct advisories in 2 packages (chromadb 1.5.9: 4, one listed twice; orjson 3.13.0: 4). No fixed versions available |
| npm audit | `frontend` | 0 vulnerabilities |
| Secret pattern search | Every file changed in Phase 13 | 0 matches |
| Full results of the GitHub Actions `security` job | PR #15 | Recorded in the PR after CI runs |

## 4. chromadb and orjson reassessment

Detail, with every advisory's ID, published severity, exposure, patched version, mitigations, residual risk and
release-blocking decision: `docs/security/DEPENDENCY_ADVISORIES.md`, "Phase 13 final verification". Summary:

* chromadb: 2 **Critical** and 2 **High** (published). All four concern the Chroma **server** HTTP API and its
  authorisation. Production refuses `chroma-http`, so the server never runs and no Chroma port exists.
* orjson: 4 advisories with **no published severity** in the sources reachable here (memory-safety and parsing
  defects). orjson is called only by the Chroma server and HTTP client (static check) and made **0 calls** on the
  embedded path in a runtime check with a 10,180-chunk index. PreventVital does not call it; Flask uses `json`.
* No fixed release exists for any of the eight; they are **unresolved**, not resolved.
* Decision proposed by this review: not release-blocking for the embedded configuration of a research MVP;
  **release-blocking** for any configuration that runs a Chroma server. This needs the security reviewer's sign-off.

## 5. Not done

Penetration test (none has been carried out); independent code review; threat-model review by a second person; DPDP legal review; denial of
service and load testing beyond the measurements in `PHASE13_INTEGRATION_DEPLOYMENT.md`; review of the hosting
provider's controls; dependency licence review for the container image.
