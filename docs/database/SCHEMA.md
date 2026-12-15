# Database schema (revision 0002)

SQLAlchemy 2 models in `preventvital/models.py`; Alembic migrations in `migrations/versions/`.
`tests/foundation/test_migrations.py` fails if models and migrations drift apart. It checks SQLite always, and PostgreSQL when `PREVENTVITAL_TEST_POSTGRES_URL` is set.

All timestamps are timezone-aware UTC. Ids are 32-character random hex UUIDs unless noted.

## Revision 0001: existing MediBot chat tables (unchanged)

Created by MediBot before migrations existed. Old databases are **stamped**, not rebuilt, so saved chats are kept. The only difference on fresh installs is that the role CHECK constraint is named (`ck_messages_role`), because Alembic's naming convention requires names.

| Table | Columns |
|---|---|
| `conversations` | `id` TEXT PK, `owner` TEXT (device id), `title` TEXT, `created_at` REAL, `updated_at` REAL; index `idx_conv_owner` |
| `messages` | `id` INTEGER PK, `conversation_id` → conversations (CASCADE), `role` TEXT CHECK in ('user','bot'), `content` TEXT, `created_at` REAL; index `idx_msg_conv` |

## Revision 0002: foundation

```
users 1──* user_roles *──1 roles
  │
  ├──* auth_sessions            (OwnedMixin)
  ├──* password_reset_tokens    (OwnedMixin)
  ├──1 user_profiles            (encrypted fields)
  └──* consent_records          (OwnedMixin)

data_deletion_requests.user_id   (no FK: kept as evidence after erasure)
audit_events.actor_user_id       (no FK: survives erasure; append-only)
```

### `users`
| Column | Type | Notes |
|---|---|---|
| id | String(32) PK | |
| email | String(254) UNIQUE NULL | lower-cased; NULL after erasure |
| password_hash | String(255) NULL | Argon2id; NULL after erasure |
| status | String(16) | CHECK `active`/`disabled`/`deleted` |
| created_at, updated_at | timestamptz | |
| last_login_at, password_changed_at, deleted_at | timestamptz NULL | |

### `roles` (seeded: 1 `patient`, 2 `clinician`, 3 `admin`)
`id` Integer PK, `name` String(32) UNIQUE, `description` String(200).

### `user_roles`
`user_id` → users (CASCADE), `role_id` → roles (CASCADE), composite PK; `granted_at`; `granted_by` String(32) NULL (no FK).

### `auth_sessions`
`id` PK; `user_id` → users (CASCADE, indexed); `token_hash` String(64) UNIQUE (SHA-256 of the cookie token); `created_at`, `last_seen_at`, `expires_at`, `revoked_at` NULL; `user_agent` String(200) NULL.

### `password_reset_tokens`
`id` PK; `user_id` → users (CASCADE, indexed); `token_hash` UNIQUE; `created_at`, `expires_at`, `used_at` NULL.

### `user_profiles`
| Column | Type | Notes |
|---|---|---|
| user_id | String(32) PK → users (CASCADE) | one profile per user |
| display_name | Text NULL | **encrypted** (`pv1:` + Fernet token) |
| language | String(16) NULL | e.g. `en`, `hi-IN` |
| health_data | Text NULL | **encrypted JSON**: `{age, sex, allergies[], conditions[], medications[]}`; requires `health_data_storage` consent |
| created_at, updated_at | timestamptz | |

### `consent_records`
`id` PK; `user_id` → users (CASCADE, indexed); `purpose` String(48); `notice_version` String(32); `status` CHECK `granted`/`withdrawn`/`superseded`; `granted_at`; `withdrawn_at` NULL; `withdrawal_reason` String(48) NULL (`user_withdrawal`, `account_deletion`, `new_notice_version`). Index `(user_id, purpose)`. Rows are never deleted by the application.

### `audit_events` (append-only)
`id` BigInteger PK (Integer on SQLite); `occurred_at` (indexed); `actor_user_id` NULL (indexed); `action` String(64) (indexed); `outcome` (`success`/`failure`/`denied`); `target_type`, `target_id` NULL; `request_id`; `ip_hmac` (HMAC-SHA256 of client IP); `details` JSON (allow-listed keys only, no health data).
Database triggers reject UPDATE and DELETE on both SQLite and PostgreSQL.

### `data_deletion_requests`
`id` PK; `user_id` String(32) (indexed, no FK); `scope` (`account`); `status` CHECK `scheduled`/`completed`/`cancelled`/`failed`; `requested_at`; `scheduled_for`; `completed_at` NULL; `summary` JSON (row counts only).

## Extension points for later phases (not created yet)

Future patient-owned tables (`lab_reports`, `lab_observations`, `vital_scores`, `risk_flags`, `program_enrollments`, `assistant_memory`, account-linked conversations) must:

1. inherit `OwnedMixin` (adds `user_id` → users, CASCADE, indexed);
2. be read only through `owned_query()` / `get_owned_or_404()`;
3. use `EncryptedText` / `EncryptedJSON` for health content, and keep file blobs outside the DB, encrypted;
4. register `@on_account_erasure` (and `@consent.on_withdraw(purpose)` where a consent covers them);
5. come with an Alembic migration and a test.

Their columns are intentionally not designed yet: they depend on the product specification and clinical sign-off. **[SPEC]**

## Running migrations

```bash
flask --app app preventvital migrate          # recommended (handles legacy databases)
DATABASE_URL=postgresql://... alembic upgrade head
DATABASE_URL=postgresql://... alembic downgrade 0001   # removes all foundation tables and their data
```
