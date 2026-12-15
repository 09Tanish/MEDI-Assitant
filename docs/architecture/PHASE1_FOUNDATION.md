# Phase 1: Secure backend foundation (PR 1)

**Branch:** `feature/preventvital-phase1-foundation`, based on `feature/preventvital-phase0-audit`
**Scope:** accounts, roles, consent, encryption, audit, deletion, migrations and security hardening.
**Out of scope (later phases):** lab OCR, RAG, Vital Score, risk rules, program matching, personalised advice, clinical thresholds. None of these were added.

> The *VITA & Vital Score AI Upgrades Implementation Plan* was still not available when this PR was written. Decisions that depend on it are marked **[SPEC]**. Decisions that need a lawyer are marked **[LEGAL]**.

---

## 1. What changed

```
app.py                       create_app() now calls preventvital.init_foundation(); all existing routes unchanged
preventvital/                new package (the existing chatbot/ package is untouched)
  config.py                  Development / Testing / Production configuration from environment variables
  models.py                  SQLAlchemy 2 models (see docs/database/SCHEMA.md)
  migrate.py                 Alembic runner; stamps pre-migration MediBot databases at 0001
  cli.py                     flask --app app preventvital {migrate, revision, create-admin, process-deletions,
                             rotate-encryption, generate-key}
  core/db.py                 engine, per-request session, transaction() context manager, UTC datetimes
  core/crypto.py             Fernet field encryption, key ring with rotation, EncryptedText/EncryptedJSON types
  core/audit.py              append-only audit events in their own transaction; detail allow-list; HMAC'd IPs
  core/authz.py              current_user, @login_required, @roles_required, owned_query, get_owned_or_404
  core/security.py           request ids, security headers, HTTPS redirect, HSTS, ProxyFix, CSRF
  core/ratelimit.py          sliding-window limiter (per process)
  core/logredact.py          log filter that redacts emails, phones, ID numbers, tokens and passwords
  core/errors.py             ApiError, strict JSON parsing (unknown fields rejected), email validation
  accounts/                  Argon2id passwords and policy, sessions, reset tokens, mail transports
  consent/                   consent purposes (versioned notices) and ledger (grant, withdraw, cascade)
  privacy/erasure.py         withdrawal erasure handlers, account erasure, scheduled deletion
  api/                       /api/v1 blueprint: auth.py, me.py, admin.py
migrations/                  alembic env + 0001 (existing chat tables) + 0002 (foundation)
tests/foundation/            84 tests (83 run by default; the PostgreSQL test needs a database URL)
.github/workflows/tests.yml  CI: full suite plus PostgreSQL migration test
```

## 2. Request flow for `/api/v1`

```
request
  → ProxyFix (production: trust 1 proxy for X-Forwarded-Proto/For/Host)
  → before_request: request id; production redirects http → https (except /api/health)
  → blueprint before_request: CSRF check on non-GET (X-CSRF-Token must match the session; Origin must match host)
  → endpoint: rate limit → strict JSON validation → authz (login / role / ownership)
              → transaction() → audit.record() after commit
  → after_request: CSP, X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy, COOP, HSTS, no-store
  → teardown: DB session rolled back if still open, then closed
```

The anonymous MediBot routes (`/`, `/api/chat`, `/api/profile`, …) go through the same headers and HTTPS rules, but otherwise behave exactly as before. **Emergency detection still runs first** inside `MediBot.respond()`, which this PR did not modify.

## 3. Authentication design

| Topic | Design |
|---|---|
| Password hashing | Argon2id (`argon2-cffi` defaults: t=3, m=64 MiB, p=4). Transparent rehash on login when parameters change. |
| Password policy | 12–128 characters, at least 4 distinct characters, not the email address, small common-password blocklist. [Recommended later: breached-password check.] |
| Sessions | A random 256-bit token is stored in the signed Flask cookie (HttpOnly, SameSite=Lax, Secure in production). The server keeps **only its SHA-256** in `auth_sessions`. Idle timeout 30 min, absolute 12 h. Logout revokes the row, so a copied cookie stops working. |
| Password change | Requires the current password. Revokes every other session. |
| Password reset | Single-use token, 30 minutes, stored hashed. Issuing a new token invalidates older ones. The response is always identical, so it does not reveal whether an account exists. A reset revokes all sessions. The link uses a URL fragment (`#token=`), so the token does not appear in server logs or referrers. |
| Enumeration | Login errors are generic, and unknown emails are still hashed against a dummy value to equalise timing. **Registration returns 409 for an existing email** (known trade-off, mitigated by rate limiting; an email-verification flow would remove it). |
| Rate limits | login: 10 / 15 min per account, 50 / 15 min per IP; register: 10 / h per IP; reset request: 5 / h per IP and per email; reset confirm: 20 / h per IP; re-authentication (password change, deletion): 10 / 15 min per account. These are security defaults, not clinical values. |
| CSRF | Synchronizer token (`GET /api/v1/auth/csrf` → `X-CSRF-Token` header) plus an Origin check. The token is rotated at login and logout. |
| Roles | `patient` (public registration), `clinician`, `admin`. Registration rejects any extra field, so `roles`, `role` or `is_admin` cannot be sent. The first admin is created with the CLI. Admins grant or revoke roles and cannot remove their own admin role. |

## 4. Authorization pattern (required for every future patient-owned resource)

```python
class LabReport(OwnedMixin, Base): ...           # adds user_id FK + index

rows = get_session().scalars(owned_query(LabReport)).all()   # always filtered by owner
report = get_owned_or_404(LabReport, report_id)              # other users' rows → 404 + audit event
```

Administrators manage accounts but get **no** route to health profiles. Clinician access to patient data needs a patient-authorised care relationship, consent and its own audit trail. That is not designed yet. **[SPEC]**

## 5. Consent

Purposes: `health_data_storage`, `lab_report_processing`, `personalized_ai`, `conversation_memory` (these three need `health_data_storage`), `third_party_ai_processing`, `employer_wellness_sharing` (defined but **cannot be granted in this release**).

* Nothing is granted at registration. A grant needs `"granted": true` exactly and the **current** `notice_version`.
* A consent counts only for the current notice version. Publishing a new version requires consent again; the old record is marked `superseded`.
* Withdrawal cascades to dependent purposes and runs erasure handlers (`health_data_storage` → stored health profile deleted).
* Records are never deleted: they are evidence of what was agreed and when. **[LEGAL]** retention period.
* Notice texts are **drafts** (`0.1-draft`) awaiting legal review. **[LEGAL]**

## 6. Data deletion

`POST /api/v1/me/deletion-requests` with the password and `"confirm": "DELETE MY ACCOUNT"`.

* Grace period `PREVENTVITAL_DELETION_GRACE_SECONDS` (default 0 = immediate). With a grace period, the request is `scheduled`, can be cancelled, and is executed by `flask --app app preventvital process-deletions` (run it on a schedule). **[LEGAL]** grace period.
* Erasure deletes the profile, sessions, reset tokens and role links; withdraws all consents; and turns the user row into a tombstone (no email, no password). The email can register again.
* Kept: the tombstone id, consent records, audit events and the deletion request. These hold no health data or email. **[LEGAL]** confirm this retention.
* Future modules **must** register `@on_account_erasure` handlers that delete their rows and stored files.
* Known gap: anonymous chats saved with "Save chats on this device" belong to a device cookie, not to an account, so account deletion does not remove them. The user can delete them from the chat sidebar, as before.

## 7. Configuration

| | development | testing | production |
|---|---|---|---|
| Auto-migrate at start | yes | yes | **no** (run `preventvital migrate`) |
| Database | SQLite (`database/medibot.db` or `db_path`) | SQLite temp file | **PostgreSQL required** (SQLite only with `PREVENTVITAL_ALLOW_SQLITE=1`) |
| Data key | generated `database/.data_key` | fixed test-only key | **`PREVENTVITAL_DATA_KEYS` required** |
| Secret key | generated `database/.secret_key` | generated | **`MEDIBOT_SECRET_KEY` required** |
| HTTPS redirect / HSTS | no | no | yes / 1 year |
| Secure cookies | no | no | yes |
| Mail | console | memory | none (configure SMTP) |

Production start-up fails with a clear error if a required secret is missing.

## 8. Test results (measured on 2026-12-15, Python 3.13)

* Default run: **150 passed, 1 skipped**. The 67 original tests pass unchanged, and 83 of the 84 new foundation tests run.
* With `PREVENTVITAL_TEST_POSTGRES_URL` pointing at a disposable local PostgreSQL 16: **151 passed, 0 skipped**. The extra test covers upgrade, model and migration parity, the append-only trigger, downgrade and re-upgrade on PostgreSQL. The register → consent → profile → cross-user → delete flow was also run manually against PostgreSQL. CI is configured to run the same test against a `postgres:16` service, but it has not run yet, so its result is not known.
* Only change to existing test files: `tests/conftest.py` sets `PREVENTVITAL_ENV=testing` and clears database or key variables, so tests never use real configuration.

## 9. Assumptions

1. Flask and the existing chatbot are kept; the foundation is additive.
2. Production uses PostgreSQL; SQLite is for development and tests.
3. Health-profile fields are exactly the existing anonymous profile fields (age, sex, allergies, conditions, medications), plus non-health `display_name` and `language`. No new clinical fields.
4. Security timeouts and limits above are engineering defaults, adjustable in `preventvital/config.py`.
5. Single gunicorn worker (as before). The in-memory rate limiter needs a shared store before scaling out.

## 10. Remaining blockers and open decisions

| Item | Owner |
|---|---|
| The product specification document is still missing | Product |
| Consent notice wording, versioning policy, retention of consent and audit records, deletion grace period, breach-notification process | **[LEGAL]** DPDP review |
| Clinician access model (care relationship, scope, consent) | **[SPEC]** + clinical governance |
| Email verification and the SMTP provider | Product / infrastructure |
| Account UI (sign-in, consent screens, privacy settings) | Phase 9 (dashboard) |
| Shared rate-limit store and DB-backed anonymous sessions before multi-worker deployment | Infrastructure |
| Independent security review and penetration test | Security |
