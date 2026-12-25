# Threat model: PreventVital foundation (Phase 1)

**Status:** an engineering threat model written alongside the code. It has **not** been independently reviewed or penetration-tested. Nothing here is a claim of production-grade security or of DPDP compliance.

## 1. Assets

| Asset | Sensitivity | Where it lives |
|---|---|---|
| Health profile (age, sex, allergies, conditions, medications) | Sensitive personal data (health) | `user_profiles.health_data`, encrypted |
| Display name, email | Personal data | `user_profiles.display_name` (encrypted), `users.email` (plaintext, needed for login lookup) |
| Password hashes | Secret | `users.password_hash` (Argon2id) |
| Session and reset tokens | Secret | Browser cookie or email; DB stores SHA-256 only |
| Consent records | Legal evidence | `consent_records` |
| Audit trail | Integrity-critical | `audit_events` (append-only) |
| Encryption keys, session signing key | Critical secrets | Files or environment variables; data keys preferably wrapped in a key file (`docs/operations/KEY_MANAGEMENT.md`) |
| Anonymous chats | Personal data (may contain health info) | Database, six hours, encrypted with a key derived from the session cookie; with the data keys and for longer only if the user opts in (audit package 6) |

## 2. Trust boundaries

Browser ↔ (TLS, terminated at the platform proxy) ↔ Flask app ↔ PostgreSQL. Operators with shell or database access are trusted but audited where possible. A future external LLM provider is **untrusted** and needs separate consent (`third_party_ai_processing`); it is not called by any code in this phase.

## 3. Threats and controls (STRIDE)

| # | Threat | Control in this PR | Residual risk / follow-up |
|---|---|---|---|
| S1 | Credential stuffing or brute force | Per-account and per-IP rate limits, generic errors, Argon2id | Since audit package 2 the limits are in the database and survive a restart, and staff need a second factor. Patients have none. See `ACCOUNT_SECURITY.md`. |
| S2 | Session hijacking via a stolen cookie | HttpOnly, Secure (prod), SameSite=Lax; server-side revocable sessions; idle and absolute timeouts; logout revokes | No device or IP binding. XSS would still allow actions inside the session (see T2). |
| S3 | Session fixation | Fresh random token at every login; CSRF token rotated | — |
| S4 | Password-reset abuse | Single-use, 30-min, hashed tokens; newest token only; rate limited; generic response; all sessions revoked after reset | Email account compromise = patient account compromise (inherent); a staff account also needs its second factor. Addresses are confirmed since audit package 2. |
| S5 | Account enumeration | Generic login and reset responses; timing equalised | Registration gives the same answer for every address since audit package 2 (AUD-06-006). A small timing signal from background mail work remains (`ACCOUNT_SECURITY.md` section 6). |
| T1 | CSRF | Synchronizer token + Origin check on `/api/v1`; SameSite=Lax | The legacy anonymous `/api/*` routes rely on SameSite and JSON bodies only (unchanged). |
| T2 | XSS | Strict CSP (`script-src 'self'`, no inline script); frontend inserts server text with `textContent` | CSP allows `img-src data:` for Bootstrap icons. |
| T3 | Clickjacking | `frame-ancestors 'none'`, `X-Frame-Options: DENY` | — |
| T4 | SQL injection | SQLAlchemy ORM and bound parameters only; no string-built SQL with user input | — |
| T5 | Mass assignment / privilege escalation | Strict JSON allow-lists (unknown fields → 400); roles only via CLI or admin; admin cannot self-demote; role checks audited | — |
| T6 | Audit tampering | DB triggers block UPDATE and DELETE on `audit_events` (SQLite and PostgreSQL), plus an ORM guard | A database superuser can still drop the triggers. Ship audit events to write-once external storage in production. |
| R1 | Repudiation | Audit events for auth, profile, consent, deletion, role changes, denied access, key rotation; request ids | Not yet exported or alerted on. |
| I1 | Database theft or backup leak | Health fields encrypted with Fernet (AES-128-CBC + HMAC); keys outside the DB | Email is plaintext. Full-disk or volume encryption of the DB host is still required (infrastructure). |
| I2 | Cross-user data access (IDOR) | `owned_query` / `get_owned_or_404`; other users' ids answer 404; attempts audited | Every new patient-owned table must use this pattern (enforced by review, not by the type system). |
| I3 | Over-privileged admins | Admin API exposes accounts and audit metadata, but no health data | Admins with DB and key access can still read data: separate duties operationally. |
| I4 | Secrets or personal data in logs | Redacting log filter; audit detail allow-list; IPs stored as HMACs; reset link uses a URL fragment | Filter is best-effort (regex). Third-party library logs may bypass it if they add their own handlers. |
| I5 | Secrets in git | `.gitignore` covers `.env`, keys and DBs; `.env.example` only; production refuses to start without env secrets | Add secret scanning (e.g. GitHub secret scanning or gitleaks) in CI. |
| I6 | Transport interception | HTTPS redirect + HSTS (1 year) in production; ProxyFix limited to 1 trusted proxy | TLS configuration is the platform's responsibility. |
| D1 | Resource exhaustion through Argon2 | Rate limits; 64 KB request size limit (unchanged) | Large-scale DoS protection belongs to the platform or CDN. |
| L1 | Malicious upload (parser exploit, polyglot, decompression bomb) | Magic-byte type check + extension match; one file per request; size, page, pixel and minimum-dimension limits checked before decoding; DecompressionBomb treated as an error; encrypted PDFs rejected; OCR timeout; files never executed | PyMuPDF, Pillow, libheif and Tesseract parse untrusted input in the web process: keep them patched; consider a sandboxed worker (seccomp/container) and AV scanning before production. |
| L2 | Stored XSS via report content or the original file | Extracted text rendered with `textContent` only; original PDFs served as attachments, images inline with `default-src 'none'; sandbox` CSP, `nosniff`, `no-store` | — |
| L3 | Path traversal / file enumeration | Storage names are random 128-bit hex, validated by regex and resolved inside the storage dir; user filenames never touch the filesystem | — |
| L4 | Cross-user lab access | All lab routes use `get_owned_or_404`; observation must also belong to the report in the URL; denials audited | — |
| L5 | Report content leaking into logs or audit | No content logged; audit details allow-listed (counts, codes, size, type); tests scan logs and audit for synthetic values | Tracebacks from third-party parsers are logged without file content, but library messages could include text fragments; review in production logging. |
| L6 | Wrong values confirmed (OCR error) | Raw values + source line + original file shown side by side; blocking warnings for unreadable numbers; confirmation is explicit | Users can still confirm a wrong but valid-looking number. Accuracy on real reports is unmeasured. |
| D2 | OCR resource exhaustion | Per-user upload rate limit (20 per hour), 500-report quota, page and pixel limits, OCR timeout | Inline processing holds a worker for up to about 60 s per page set; move to a job queue before scale. |
| E1 | Clinician over-reach | Clinician role has no patient-data endpoints yet | Design a care-relationship model before adding any. **[SPEC]** |

## 4. Key management

* `PREVENTVITAL_DATA_KEYS` is a comma-separated list, newest first. The first key encrypts; all keys decrypt.
* **Rotation:** (1) generate a key (`flask --app app preventvital generate-key`); (2) deploy with `NEW,OLD`; (3) run `flask --app app preventvital rotate-encryption`, which re-encrypts every profile, lab record and stored lab file with the newest key; (4) deploy with `NEW` only; (5) destroy the old key after the backup-retention period, because backups still need it.
* **Loss of all keys = permanent loss of encrypted health data.** Store keys in a secrets manager with its own backup, separate from database backups.
* Suspected key compromise: rotate immediately, revoke sessions (rotate `MEDIBOT_SECRET_KEY`, which logs everyone out), and review audit events.

## 5. Backup requirements (infrastructure, not implemented in code)

* Automated, encrypted PostgreSQL backups with point-in-time recovery; restore tested regularly.
* Encryption keys backed up separately from database backups, with access logged.
* Restoring a backup can bring back data a user has since asked to delete. Re-apply completed `data_deletion_requests` after any restore. **[LEGAL]** documented procedure.
* Backup retention aligned with the deletion policy. **[LEGAL]**

## 6. Infrastructure dependencies still open

Managed PostgreSQL with encryption at rest; persistent, encrypted, backed-up storage for lab files (and `tesseract-ocr` on the host); a secrets manager; SMTP or a transactional email provider; shared rate-limit store; centralised log storage with redaction preserved; audit export to write-once storage; WAF/CDN; monitoring and alerting on `auth.login` failures and `authz.*` denials; secret scanning in CI; dependency vulnerability scanning.

## 7. Knowledge retrieval (PR 3)

| Threat | Control |
|---|---|
| Prompt injection via an ingested document | Instruction-like chunks are flagged at ingestion and never embedded, retrieved or sent to a model. Evidence is wrapped as untrusted, with tag characters neutralised. Generated sentences must be supported by their cited evidence. |
| Prompt injection via the question | `safety.precheck` refuses instruction-like questions before retrieval. |
| Fabricated citations, numbers or references | The verifier drops sentences with unknown `[n]` markers, numbers or references not in the cited evidence. Every final citation is re-checked against the registry. |
| Unsafe medical output | Emergency detection and MediBot guards run before retrieval. Output is filtered for doses, diagnoses, normal/abnormal statements, medicine changes and false reassurance. |
| Unreviewed content reaching users | Separate `unreviewed_dev` collection. Production forces `KNOWLEDGE_ALLOW_UNREVIEWED` off in config and again at query time. Reviews are clinician-only and version-bound. |
| Unauthorised index changes | Ingest, delete, reindex and import are admin-only; review is clinician-only. All are CSRF-protected, rate-limited and audited. |
| Disclosure of personal data | RAG has no access to profiles, labs or records. Questions are not stored or logged. External LLM use requires `third_party_ai_processing` consent. |
| Index outage taking down the chatbot | `/api/chat` does not use the knowledge package. Knowledge failures degrade to lexical retrieval or a 503 on knowledge endpoints only. |
| Malicious uploads | Size limit, magic-byte and extension match, encrypted-PDF rejection, page cap, UTF-8 only for text formats. |

## 8. Phase 18 evidence and illustration ingestion (reassessed 2026-12-17)

Phase 18 changed the ingestion pipeline (PDF guidance from ICMR and NHM, more PMC and NCI pages, 86 raster
illustrations). The earlier controls were re-checked rather than assumed sufficient.

| Threat | Control | Evidence |
|---|---|---|
| SSRF through acquisition | Exact host allow-list (two hosts added: `www.icmr.gov.in`, `nhm.gov.in`); HTTPS only; hosts resolving to private, loopback or link-local addresses refused; at most 3 redirects, each target re-validated | `preventvital/knowledge/acquisition.py`; `tests/knowledge/test_pr8b.py` |
| Malicious or malformed PDF | PyMuPDF reads text spans only (no links, annotations, attachments, JavaScript or metadata); `%PDF-` magic check; encrypted and corrupt files refused; 16 MB and 400-page caps; parsing only in the administrator's acquisition step, never on user uploads | `tests/knowledge/test_phase18_lifecycle.py::test_pdf_*` |
| Archives | No archive format is accepted by acquisition or illustration import | corpus methods (`preventvital/knowledge/corpus.py` `METHODS`): `medlineplus_topic`, `html_page`, `pmc_oa`, `who_summary`, `pubmed_metadata`, `pdf_document` |
| Malicious SVG | SVGs are sanitized (no DTD/entities, scripts, event handlers, external references or foreign content). The 86 new assets are raster (WebP); only 1 SVG exists, unchanged from Phase 12 | `tools/illustrations.py`; `tests/test_illustrations.py` |
| Image decompression bomb | Pillow's default pixel limit applies; downloads come from one fixed host at a fixed 960 px width; every web copy is pinned by SHA-256 | `tools/illustrations.py --check` |
| Evidence poisoning (a source with wrong or manipulated content) | All 100 new documents are `pending_review` and excluded from approved-only production retrieval; licences and checksums recorded; duplicates, retractions and numeric conflicts detected, conflicts sent to clinicians and never resolved automatically; clinician-audience content withheld from patients | `docs/research/EVIDENCE_LIFECYCLE.md`; HAZ-042, HAZ-043 |
| Instructions inside documents | Unchanged PR 3 controls (§7): instruction-like chunks are flagged and never retrieved; retrieved text is wrapped as untrusted data | `tests/knowledge/` |
| Patient data leaving the system | Research sources are fetched only by administrators with fixed URLs; no patient record or question is sent to them; questions are not logged or stored in analytics | `docs/security/DATA_PRIVACY.md` |

Residual risk: low, not zero. PyMuPDF and the chromadb/orjson advisories (`DEPENDENCY_ADVISORIES.md`) need
security-reviewer sign-off; no independent security review has been done.

## 9. People and workflows (Phase 24, 2026-12-23)

| Who | What they could do wrong, or have done to them | Controls | What remains |
|---|---|---|---|
| Anonymous visitor | Flood the chat; fill memory; read saved chats from a stolen disk | Address limit, bounded store, encrypted saved chats, deletion after 365 days | Many addresses at once need protection by the platform |
| Patient | Read another person's record; upload a file that breaks the reader; erased data returning from a backup | Every route tested with foreign ids; supervised reader with limits; erasure ledger | First file check runs in the web process |
| Clinician | Approve own work; look at patient records | Separation of author and reviewer; no patient-record route exists | Clinician identity is not verified (W10) |
| Researcher | Bring in a poisoned or retracted source; take out patient data | Review before use, instruction screening, quarantine; no patient data in research paths | A reviewer can be deceived by wrong but calm text |
| Administrator | Stolen password; change of the audit log | Audit of staff actions, append-only table, keyed seals, counts-only monitoring | A false sign-in page can collect password and code (no passkeys yet); database owner with the sealing key |
| Supplier | Changed package or CI action | Hash-locked packages, pinned actions, advisory check, SBOM | Advisories without fixes (W08) |

Changes to earlier rows: T6 now has seals; D2 now uses a queue and a separate process; the scheduled deletions of section 5 are
applied by `maintenance`; dependency findings now fail CI unless reviewed.

## 10. Approval and release (2026-12-25, `CHG-2026-046`)

| Threat | Control | Left over |
|---|---|---|
| One person approves alone, twice or with two accounts | Two counted places, one registration for one account, checked at every use | Convincing false identities; the check against the register is human |
| Administrator skips the review | No role, field or setting skips it; the administrator is no reviewer | Direct access to the database |
| Content changes after approval | Digest compared at every use | – |
| Closed function called directly | One lock before every API route, unlisted routes refused; checks in engine and worker behind it | Development servers are not locked |
| Stop is lifted by the person who caused it | Another administrator is needed | Two administrators who agree; the server setting |
| Everything is copied with a stolen session | The export asks for the password and is limited and logged | Password and session both stolen |
