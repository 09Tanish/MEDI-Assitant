# Database schema (revision 0008)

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
`id` PK; `user_id` → users (CASCADE, indexed); `token_hash` String(64) UNIQUE (SHA-256 of the cookie token); `created_at`, `last_seen_at`, `expires_at`, `revoked_at` NULL; `user_agent` String(200) NULL; `second_factor_at` NULL (0021): when the second factor was last confirmed in this session. A session of a staff member without it counts as signed out.

### `password_reset_tokens`
`id` PK; `user_id` → users (CASCADE, indexed); `token_hash` UNIQUE; `created_at`, `expires_at`, `used_at` NULL.

### `rate_limits` (0021)
`key_hash` String(64) PK (keyed hash of the limited account, address or network); `started_ms`, `used`, `used_before`, `noted_until_ms`, `expires_ms` (indexed). Shared by all processes; expired rows are removed.

### `staff_second_factors` (0021)
`user_id` PK → users (CASCADE); `secret` and `pending_secret` **encrypted**; `confirmed_at` NULL; `last_step` BigInteger (a code works once); `setup_code_hash`, `setup_expires_at`, `setup_issued_by` NULL; `updated_at`.

### `staff_recovery_codes` (0021)
`id` PK; `user_id` → users (CASCADE, indexed); `code_hash` UNIQUE; `created_at`; `used_at` NULL.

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

### `deletion_entries`

`id` PK; `line` String(80), indexed: one line of the list of deletions (random numbers only); `created_at`. Saved in the same transaction as the deletion (migration 0026). `maintenance` keeps it and the file outside the database equal; after a restore only the file counts.

### `data_deletion_requests`
`id` PK; `user_id` String(32) (indexed, no FK); `scope` (`account`); `status` CHECK `scheduled`/`completed`/`cancelled`/`failed`; `requested_at`; `scheduled_for`; `completed_at` NULL; `summary` JSON (row counts only).

## Revision 0003: lab report intelligence (PR 2)

Models in `preventvital/labs/models.py` (registered on the shared metadata). All four tables are patient-owned (`user_id` → users, CASCADE, indexed). `pv1:` = Fernet-encrypted text.

### `lab_reports`
`id` PK; `status` CHECK `uploaded`/`processing`/`review_required`/`confirmed`/`failed`/`deleted`; `original_filename` Text (encrypted) NULL; `content_type` String(64); `file_kind` CHECK `pdf`/`image`; `size_bytes`; `content_hmac` String(64) NULL (keyed HMAC, duplicate notice only); `storage_key` String(64) NULL (random file name; NULL once deleted); `page_count` NULL; `extractor_version` NULL; `metadata_raw`, `metadata_user`, `metadata_confirmed` Text (encrypted JSON) NULL; `warnings` JSON (codes only); `error_code` String(48) NULL; `stats` JSON (counts only); `created_at`, `updated_at`, `processed_at`, `confirmed_at`, `deleted_at`. Index `(user_id, status)`.

### `lab_extraction_jobs`
`id` PK; `report_id` → lab_reports (CASCADE, indexed); `status` CHECK `queued`/`running`/`succeeded`/`failed`; `extractor_version`; `error_code`; `stats` JSON (counts); `created_at`, `started_at`, `finished_at`. No report content.

### `lab_observations`
`id` PK; `report_id` → lab_reports (CASCADE, indexed); `position`; `status` CHECK `pending`/`confirmed`/`rejected`; `raw` Text (encrypted JSON, NOT NULL, never modified); `normalized`, `user_values`, `confirmed` Text (encrypted JSON) NULL; `warnings` JSON (codes); `confidence` Float; `source_page`; `scorable` Boolean; `created_at`, `updated_at`, `confirmed_at`. Index `(user_id, status)`. The catalogue test id is inside the encrypted JSON, not a plaintext column.

### `lab_revisions`
`id` PK; `report_id` → lab_reports (CASCADE, indexed); `observation_id` → lab_observations (CASCADE, indexed) NULL for metadata edits; `kind` CHECK `observation`/`metadata`; `sequence` (per report); `changes` Text (encrypted JSON `{field: {from, to}}`); `reason` Text (encrypted) NULL; `created_at`. Append-only by convention (the application never updates them; they are deleted with the report or account).

Original files are **not** in the database: they are Fernet-encrypted files in `PREVENTVITAL_LAB_STORAGE_DIR`, named by `storage_key`.

## Revision 0004: medical knowledge registry (PR 3)

Models in `preventvital/knowledge/models.py`. These tables hold reference documents, not patient data: they are not user-owned and not encrypted, and they must never contain patient information. Vectors are a table of the same database since audit package 6 (before: ChromaDB in `PREVENTVITAL_KNOWLEDGE_DIR`), derived from these tables and rebuildable with `preventvital knowledge reindex`.

### `knowledge_documents`
* **Identity and lifecycle:** `id` PK; `doc_key` String(120), indexed, stable across versions; `version`; `status` CHECK `active`/`superseded`/`deleted`.
* **Provenance:** `title`; `organization`; `source_url`; `publication_date` (as published); `guideline_version`; `license` (NOT NULL); `category`; `language`; `file_format`; `file_name`; `checksum` (SHA-256 of the ingested bytes); `extra` JSON (e.g. cited sources).
* **Ingestion and review:** `ingested_at`, `ingested_by` (user id, no FK); `review_status` CHECK `pending_review`/`approved`/`rejected`; `reviewer_user_id`, `reviewer_name`, `reviewed_at`, `review_note`.
* **Index state:** `chunk_count`, `flagged_chunks`, `embedding_model`, `indexed_at`.
* **Constraints:** UNIQUE `(doc_key, version)`; index `(status, review_status)`.

### `knowledge_chunks`
`id` PK, stable: sha256(doc_key | version | seq | text sha)[:32]; `document_id` → knowledge_documents (CASCADE, indexed); `seq`; `page` NULL; `section` NULL; `text`; `text_sha`; `flags` JSON (`instruction_like`).

## Revision 0005: clinical rules and lab interpretations (PR 4)

### `clinical_rule_configs` (not patient data: not owned, not encrypted)
`id` PK; `rule_id` String(80), indexed; `version`; UNIQUE `(rule_id, version)`; `kind` CHECK `critical_value`/`borderline`; `test_id`; `unit`; `synthetic` Boolean; `config` JSON (the validated configuration, verbatim) and `checksum` (SHA-256 of it); `effective_date` Date; `status` CHECK `draft`/`approved`/`retired`/`rejected`; `created_by`, `created_at`; `approver_user_id`, `approver_name`, `approval_date`, `review_note` (written only by the clinician review endpoint); `retired_at`, `retired_by`. Index `(test_id, status)`. User ids have no FK so the governance trail survives account erasure.

### `lab_interpretations` (OwnedMixin, encrypted)
`id` PK; `user_id` → users (CASCADE); `observation_id` → lab_observations (CASCADE); `report_id` → lab_reports (CASCADE, indexed); `status` CHECK `current`/`superseded`; `engine_version`; `input_fingerprint` (keyed HMAC of engine version, input, population and rule checksums); `result_state`; `record` **EncryptedJSON** (inputs snapshot, population used, rule versions and snapshots, refused rule codes, result, range used, evidence chunk ids, limitations); `calculated_at`. Index `(observation_id, status)`. Rows are erased on report deletion (cascade), `lab_report_processing` / `health_data_storage` withdrawal and account erasure.

## Revision 0006: Vital Score (PR 5)

### `scoring_configs` (not patient data: not owned, not encrypted)
`id` PK; `formula_id` String(80), indexed; `version`; UNIQUE `(formula_id, version)`; `synthetic` Boolean; `config` JSON (validated configuration, verbatim) and `checksum` (SHA-256); `effective_date`, `expiry_date` Date; `status` CHECK `draft`/`approved`/`retired`/`rejected`/`demo_active` (indexed); `created_by`, `created_at`; `approver_user_id`, `approver_name`, `approval_date`, `review_note` (written only by the clinician review endpoint); `retired_at`, `retired_by`. User ids have no FK so the governance trail survives account erasure. `demo_active` is reachable only for synthetic rows, only outside production.

### `vital_score_snapshots` (OwnedMixin, encrypted)
`id` PK; `user_id` → users (CASCADE); `status` CHECK `current`/`superseded`; `score_status` (engine result state); `formula_id`, `formula_version`, `config_checksum`, `synthetic`; `engine_version`; `input_fingerprint` (keyed HMAC); `record` **EncryptedJSON** (candidate inputs, configuration snapshot, population used, full result with domain breakdown, parameter contributions, coverage, explanation); `calculated_at`. Index `(user_id, status)`.

### `vital_score_inputs` (OwnedMixin)
`id` PK; `user_id` → users (CASCADE); `snapshot_id` → vital_score_snapshots (CASCADE); `observation_id` → lab_observations (CASCADE); `report_id` → lab_reports (CASCADE); UNIQUE `(snapshot_id, observation_id)`. Used to delete every snapshot derived from a report when the report is deleted. Snapshots and links are also erased on `lab_report_processing` / `health_data_storage` withdrawal and account erasure.

## Revision 0007: health risk engine (PR 6)

### `risk_rule_configs` (not patient data: not owned, not encrypted)
`id` PK; `rule_id` String(80), indexed; `version`; UNIQUE `(rule_id, version)`; `category`; `synthetic` Boolean; `config` JSON (validated rule, verbatim) and `checksum` (SHA-256); `effective_date`, `expiry_date` Date; `status` CHECK `draft`/`approved`/`retired`/`rejected`/`demo_active`; `created_by`, `created_at`; `approver_user_id`, `approver_name`, `approval_date`, `review_note` (written only by the clinician review endpoint); `retired_at`, `retired_by`. Index `(category, status)`. User ids have no FK so the governance trail survives account erasure. An ORM listener refuses changes to the rule's identity, configuration, checksum or dates once it has left `draft`.

### `risk_evaluations` (OwnedMixin, encrypted)
`id` PK; `user_id` → users (CASCADE, indexed); `status` CHECK `current`/`superseded`; `synthetic`; `engine_version`; `rule_count`; `input_fingerprint` (keyed HMAC of engine, mode, population used, terminology flag, rule checksums, inputs and outcome reasons); `record` **EncryptedJSON** (rule snapshots, inputs with their PR 4 interpretation, population used, per-rule results with condition trees, critical notices, refusal codes); `evaluated_at`. Index `(user_id, status)`.

### `risk_evaluation_inputs` (OwnedMixin)
`id` PK; `user_id` → users (CASCADE); `evaluation_id` → risk_evaluations (CASCADE); `observation_id` → lab_observations (CASCADE); `report_id` → lab_reports (CASCADE); UNIQUE `(evaluation_id, observation_id)`; each FK indexed. Used to delete every evaluation derived from a report when it is deleted. Evaluations and links are also erased on `lab_report_processing` / `health_data_storage` withdrawal and account erasure, and re-encrypted by `rotate-encryption`.

## Revision 0008: preventive programs (PR 7)

### `program_configs` and `program_prioritization_policies` (not patient data: not owned, not encrypted)
These tables have the same governance columns as `risk_rule_configs`: `version`, `synthetic`, `config` JSON (validated, verbatim), `checksum`, `effective_date`, `expiry_date`, `status` CHECK `draft`/`approved`/`retired`/`rejected`/`demo_active`, and the creator, approver, review and retirement columns.

* `program_configs` adds `program_id` and `category`, with UNIQUE `(program_id, version)` and an index on `(category, status)`.
* `program_prioritization_policies` adds `policy_id`, with UNIQUE `(policy_id, version)`.

An ORM listener refuses changes to identity, configuration, checksum or dates once a row has left `draft`. User ids have no FK.

### `program_evaluations` (OwnedMixin, encrypted)
`id` PK; `user_id` → users (CASCADE, indexed); `status` CHECK `current`/`superseded`; `synthetic`; `engine_version`; `program_count`; `input_fingerprint` (keyed HMAC); `evaluated_at`. Index `(user_id, status)`.

The fingerprint covers the engine, mode, program and policy checksums, inputs, risk and score evidence, population used, notices and result reasons.

`record` is **EncryptedJSON**. It holds:

* the program and policy snapshots;
* the lab inputs and population used;
* the risk and Vital Score evidence;
* the per-program results with condition trees;
* the primary selection;
* critical notices and refusal codes.

User interests are never stored.

### `program_evaluation_inputs` (OwnedMixin)
`id` PK; `user_id` → users (CASCADE); `evaluation_id` → program_evaluations (CASCADE); `observation_id` → lab_observations (CASCADE); `report_id` → lab_reports (CASCADE); UNIQUE `(evaluation_id, observation_id)`. Rows link to every observation a run read, either directly or through the risk evaluation or Vital Score it used. Deleting a report uses these links to delete the runs derived from it.

### `program_enrollments` (OwnedMixin, encrypted)
`id` PK; `user_id` → users (CASCADE, indexed); `enrolled_at`, `updated_at`, `left_at`.

* `program_key` is a keyed HMAC of the program id, so the clear columns do not reveal which program a user joined.
* `open_slot` is `'open'` while the enrollment is active or paused, and NULL once it is left (CHECK). UNIQUE `(user_id, program_key, open_slot)` therefore allows only one open enrollment per program.
* `status` CHECK `active`/`paused`/`left`; `synthetic`.
* `basis` CHECK `eligible`/`self_selected`.
* `evidence_status` CHECK `recorded`/`invalidated`/`none`.
* `record` is **EncryptedJSON**. It holds the program snapshot, the user's goals and any eligibility snapshot.

### `program_activity_records` (OwnedMixin, encrypted)
`id` PK; `user_id` → users (CASCADE); `enrollment_id` → program_enrollments (CASCADE, indexed); `completed_at`. `record` is **EncryptedJSON** and holds the activity id, kind, optional note and goal status.

### Lifecycle
* **Report deletion** deletes the linked runs and invalidates enrollment evidence from them.
* **Withdrawing `lab_report_processing`** deletes all runs and invalidates evidence. Enrollments and activities are kept.
* **Withdrawing `health_data_storage`, or account erasure,** deletes all program data.
* **`rotate-encryption`** re-encrypts all three encrypted tables.

## Revision 0009: evidence register (PR 8)

| Table | Purpose | Notes |
|---|---|---|
| `knowledge_sources` | One row per investigated source (from `knowledge/manifests/`) | Bibliographic identity, category, topics, population, geography, study type, evidence grade (only if the source states one), applicability, limitations, copyright and licensing status, acquisition status (`pending`/`acquired`/`metadata_only`/`blocked`/`failed`), retrieval date, source and corpus SHA-256. **No approval columns.** Index on (category, acquisition_status). |
| `knowledge_claims` | Statements PreventVital shows as its own text (arrest pathway steps, WHO original-summary sentences) | `claim_key` unique, `statement_sha`, `verified_in_source`, `review_status` (pending_review/approved/rejected), reviewer id/name/date. Reset to pending_review when the wording changes. |
| `knowledge_ingestion_errors` | Acquisition/import/index failures | stage, source_id, doc_key, error_code, message, occurred/resolved timestamps. |

Reference content only; no patient data in any of these tables.

## Extension points for later phases (not created yet)

Future patient-owned tables (`assistant_memory`, account-linked conversations, dashboard state) must follow the pattern `program_enrollments` uses:

1. inherit `OwnedMixin` (adds `user_id` → users, CASCADE, indexed);
2. be read only through `owned_query()` / `get_owned_or_404()`;
3. use `EncryptedText` / `EncryptedJSON` for health content, and keep file blobs outside the DB, encrypted;
4. register `@on_account_erasure` (and `@consent.on_withdraw(purpose)` where a consent covers them);
5. come with an Alembic migration and a test.

Their columns are intentionally not designed yet: they depend on the product specification and clinical sign-off. **[SPEC]**

## Revision 0010: personal health data (PR 9)

Every table below uses `OwnedMixin` (`user_id` → users, ON DELETE CASCADE, indexed). Every health value is in an
encrypted text column (`record` or `details`).

| Table | Clear columns | Notes |
|---|---|---|
| `health_observations` | `kind`, `source_kind` (CHECK self_reported / device_imported / clinician_recorded), `confirmation` (CHECK user_confirmed / pending_confirmation), `status` (CHECK current / superseded), `measured_at`, `supersedes_id` (→ self, SET NULL), `created_at`, `created_by` | Index `(user_id, kind, measured_at)` |
| `health_provenance_events` | `observation_id` (→ observations, CASCADE), `action` (CHECK), `actor_user_id`, `channel`, `at` | Encrypted `details` |
| `health_calculations` | `kind`, `formula_version`, `calculated_at` | BMI record with its inputs and limitations |
| `health_calculation_inputs` | `calculation_id` (CASCADE), `observation_id` (CASCADE) | |
| `health_lifestyle_records` | `domain`, `recorded_for`, `created_at`, `updated_at` | Index `(user_id, domain)` |
| `health_history_entries` | `category`, `created_at`, `updated_at` | |
| `health_family_history` | `entry_type` (CHECK relative_condition / premature_cvd_answer), `created_at`, `updated_at` | |
| `health_goals` | `status` (CHECK active / completed / stopped), `created_at`, `updated_at` | |
| `health_goal_checkins` | `goal_id` (CASCADE), `at` | |

Downgrading to 0009 drops these tables and their data.

## Revision 0011: clinical assurance (Phase 9B)

Governance and safety records. No table holds patient health records; incident descriptions may contain personal
text and are encrypted.

### `release_gate_decisions` (not owned, not encrypted)

Append-only human attestations that one release gate of one capability `passed`, `failed` or was `revoked`:
`capability_id`, `gate_id`, `decision`, `capability_fingerprint` (stale when the capability definition changes),
`evidence_ref`, `rationale`, `decided_by` (FK users), `decider_name`, `decider_role`, `attested`, `created_at`.
The latest decision per gate counts.

### `incident_reports` (reporter-linked, encrypted)

`reporter_user_id` (FK users, `SET NULL`), `capability_id`, `category`, `reported_severity`, `status`,
`description` (**EncryptedText**), `triage` (**EncryptedJSON** history with hazard links), `triaged_by`,
timestamps. Account erasure replaces the description and removes the reporter link.

### `review_items` and `review_decisions` (governance content only)

`review_items`: `item_type`, `ref`, `version`, `title`, `content` (JSON; identifiers, emails and phone numbers are
refused), `content_checksum`, `required_reviewers`, `status`, `created_by`; unique (`item_type`, `ref`, `version`).
`review_decisions`: one per reviewer per item version (unique `item_id`, `reviewer_user_id`) with `decision`,
`reviewer_name`, `qualification`, `comments`, `coi_declared`, `coi_details`, `content_checksum`.

Downgrading to 0010 drops these tables and their data.

## Revision 0012: VITA conversations (Phase 10)

Written only with the `conversation_memory` and `health_data_storage` consents. Deleted on consent withdrawal,
account erasure, user deletion, and after `VITA_CONVERSATION_RETENTION_DAYS` (90).

### `vita_conversations` (OwnedMixin, encrypted)

| Column | Type | Notes |
|---|---|---|
| `id` | string(32) PK | |
| `user_id` | FK users | owner; every query is owner-scoped |
| `title` | EncryptedText | first 80 characters of the first question, or a user-chosen name |
| `created_at`, `updated_at` | datetime (UTC) | index `ix_vita_conversations_user_updated` (user_id, updated_at) |
| `expires_at` | datetime (UTC) | retention deadline |

### `vita_messages` (OwnedMixin, encrypted)

| Column | Type | Notes |
|---|---|---|
| `id` | string(32) PK | |
| `conversation_id` | FK vita_conversations, ON DELETE CASCADE | index `ix_vita_messages_conversation_created` |
| `user_id` | FK users | owner |
| `role` | `user` or `assistant` (check constraint) | |
| `content` | EncryptedJSON | the question text, or the full VITA response |
| `created_at` | datetime (UTC) | |

Nothing from these tables is written to the knowledge index or the audit log (audit records mode, status and
outcome only).

## Running migrations

```bash
flask --app app preventvital migrate          # recommended (handles legacy databases)
DATABASE_URL=postgresql://... alembic upgrade head
DATABASE_URL=postgresql://... alembic downgrade 0020   # removes the shared rate limits and every second factor of staff
DATABASE_URL=postgresql://... alembic downgrade 0010   # removes Phase 9B gate decisions, incident reports and review records
DATABASE_URL=postgresql://... alembic downgrade 0009   # removes all PR 9 personal health data tables and their data
DATABASE_URL=postgresql://... alembic downgrade 0007   # removes program configs, policies, eligibility runs, enrollments and activity records
DATABASE_URL=postgresql://... alembic downgrade 0006   # removes risk rules and stored risk evaluations
DATABASE_URL=postgresql://... alembic downgrade 0004   # removes clinical rules and stored interpretations
DATABASE_URL=postgresql://... alembic downgrade 0002   # removes the lab tables and their data (files on disk stay; delete them separately)
DATABASE_URL=postgresql://... alembic downgrade 0001   # removes all foundation tables and their data
```
