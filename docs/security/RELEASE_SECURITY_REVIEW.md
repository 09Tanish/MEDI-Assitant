# Release security review: Phase 13 research MVP (R1 candidate)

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

Detail: `docs/security/DEPENDENCY_ADVISORIES.md` (updated 2026-12-17). Summary: every chromadb advisory concerns
the Chroma **server** HTTP API and its authorisation; production uses the embedded client only (`chroma-http` is
refused), so no Chroma port exists. orjson is reached only through chromadb serialising administrator-ingested
metadata and server-computed embeddings; no user-controlled string reaches it. Residual risk: low, not zero.
**Release implication:** acceptable for a research MVP only with the security reviewer's sign-off.

## 5. Not done

Penetration test; independent code review; threat-model review by a second person; DPDP legal review; denial of
service and load testing beyond the measurements in `PHASE13_INTEGRATION_DEPLOYMENT.md`; review of the hosting
provider's controls; dependency licence review for the container image.
