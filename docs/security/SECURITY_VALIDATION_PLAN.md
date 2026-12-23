# Security validation plan and Phase 9B scan results

Status key: **[VERIFIED]** run here · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]**.

> No claim of production-grade security is made. Automated scanning and tests are not a penetration test.

## 1. Automated testing in place [VERIFIED]

| Area | Tests |
|---|---|
| Authentication, sessions, CSRF, rate limits | `tests/foundation` (PR 1); `tests/security/test_account_security.py`, `test_account_security_postgres.py`, `test_production_settings.py` (audit package 2) |
| Ownership and role separation | `tests/foundation`, `tests/labs`, `tests/health`, `tests/assurance/test_access_control.py` |
| Public registration cannot grant clinician/admin | `tests/assurance/test_access_control.py::test_public_registration_cannot_assign_staff_roles` |
| Anonymous MediBot still works without an account | `tests/assurance/test_access_control.py::test_anonymous_users_keep_the_medibot_chat` |
| Upload validation (type, size, magic bytes, decompression limits) | `tests/labs` |
| Encryption at rest and key rotation (including Phase 9B tables) | `tests/foundation/test_crypto_audit_logging.py` (the rotation command in `preventvital/cli.py` also covers the Phase 9B encrypted columns) |
| SSRF-checked source acquisition; XML entity refusal | `tests/knowledge` |
| Prompt-injection handling (retrieved text is untrusted) | `tests/knowledge/test_answer.py`, `tests/knowledge/test_pr8_corpus.py` |
| CSP and security headers | `tests/foundation/test_security_and_regression.py` |
| No eval / dynamic code in rule engines | `tests/risk`, `tests/programs` |

## 2. Scans run on 2026-12-16 [VERIFIED]

Full results: `docs/security/scan_results_phase9b.json`. CI now runs both tools (`security` job): `bandit -lll`
fails the build on any high-severity finding; `pip-audit` reports but does not fail, because the current advisories
have no fixed version.

### bandit (preventvital, chatbot, app.py): 0 high, 5 medium, 7 low

| Finding | Location | Assessment | Action |
|---|---|---|---|
| B310 `urlopen` | `chatbot/llm_adapter.py:65` | URL comes from operator configuration (`OLLAMA_URL`), never from users; optional feature, off by default | Accepted; documented |
| B310 `urlopen` | `preventvital/knowledge/llm.py:84` | Same: configured provider endpoint only | Accepted; documented |
| B314 `ElementTree.fromstring` | `preventvital/knowledge/corpus.py:395` | Parses PubMed Central XML fetched by admins; entity declarations refused before parsing (mitigates XXE / billion-laughs) | Accepted; consider `defusedxml` **[PROPOSED]** |
| B615 HF download without revision pin | `preventvital/knowledge/llm.py:180-181` | Local model weights fetched by name; a changed upstream revision would change behaviour without review | **Open**: pin a revision in configuration and track it under change control **[PROPOSED]** |

### pip-audit (requirements.txt)

| Package | Advisories | Fixed version | Exposure in PreventVital | Action |
|---|---|---|---|---|
| chromadb 1.5.9 | CVE-2026-45829, -45833 (code injection via server API with `trust_remote_code`), -45831, -45830 (tenant authorisation) | none published | All four concern the **Chroma server's** HTTP API. PreventVital uses the embedded `PersistentClient` by default; the optional `HttpClient` mode would expose them if pointed at a Chroma server | Do not run a Chroma server in production; keep HTTP mode disabled; upgrade when fixed **[OPEN]** |
| orjson 3.13.0 | 4 advisories (buffer handling in `dumps`/`loads`) | none published | Transitive dependency (via chromadb); PreventVital code uses the standard `json` module | Monitor; upgrade when fixed **[OPEN]** |

## 3. Penetration test scope [PROPOSED]

To be performed by an independent tester before production; nothing has been tested yet **[UNAVAILABLE]**.

1. Authentication and session management (login, registration, password reset when built, session fixation).
2. Authorisation: horizontal (user A → user B data) and vertical (patient → clinician/admin) on every
   `/api/v1` route, including Phase 9B assurance and review routes.
3. File upload (lab reports): malicious PDFs/images, decompression bombs, polyglots, OCR resource exhaustion.
4. Injection: SQL (ORM), stored XSS in incidents/review items/notes rendered in staff pages, prompt injection via
   uploaded or retrieved content.
5. Cryptography: key handling, `pv1:` envelope, rotation.
6. Account recovery, second factor and its recovery, enumeration by content and time (`ACCOUNT_SECURITY.md`); rate limiting and denial of service on chat, ask, upload, incident endpoints.
7. Admin ingestion: SSRF, path traversal, XML attacks.
8. Infrastructure (when deployed): TLS, headers, secrets management, backups.

## 4. Other planned validation [PROPOSED]

* Dependency review on every release; SBOM generation.
* Secret scanning in CI (no secrets are in the repository; keys come only from the environment).
* Threat-model update for Phase 9B surfaces (incidents, review portal, gate decisions) in
  `docs/security/THREAT_MODEL.md`.
