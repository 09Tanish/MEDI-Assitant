# Deployment runbook (Phase 13 release candidate)

**Status on 2026-12-17: not deployed.** No hosting account, credentials or paid resources were available to this
project, so **no live deployment was performed**. Everything below was built and tested in a local container
against PostgreSQL 16 (§"What was verified"). Do not describe PreventVital as deployed or as in production use
until an operator has done the steps in this file and recorded the results.

PreventVital is a **research MVP**. A deployment must not be presented as a clinical service. Clinical capabilities
stay unavailable in production until their release gates are approved (`docs/quality/R1_RELEASE_ACCEPTANCE.md`).

## 1. What runs

| Component | How it runs in the release candidate |
|---|---|
| Flask API and the original MediBot chat | One container (`Dockerfile`) or several (§9), gunicorn (`deploy/gunicorn.conf.py`): 1 worker, 4 threads, 120 s timeout, 30 s graceful shutdown, worker recycled after 10,000 to 11,000 requests; the knowledge search is loaded before the first visitor |
| React frontend | Pre-built into `static/app` (CI checks the committed bundle matches the source). Served by Flask; no Node.js at run time |
| Database | PostgreSQL 16 (managed). Migrations run at start (`deploy/entrypoint.sh` → `flask preventvital migrate`) unless `PREVENTVITAL_SKIP_MIGRATE=1` |
| Report storage | Encrypted files on a **persistent disk** mounted at `/data` (`/data/lab_files`, mode 0700, files 0600). Never on the container's own disk |
| Report worker | `PREVENTVITAL_EMBEDDED_WORKER=1` (set in `render.yaml`) runs it beside the web server under `deploy/supervise.py`. **Uploads are queued in production: without a worker no report is read.** Elsewhere start the same image with the argument `worker` |
| Maintenance | Hourly in the same container (or the argument `maintenance`): due deletions, retention, erasures after a restore, audit seal, alerts |
| Knowledge index | A table of the database, searched in memory; the word index is a file in `/data/knowledge_index` and is made again when missing. Embeddings: `onnx`, the semantic model that is part of the image (since audit package 5). After a change of the model or of the import, import the sources again; the index of another model is not used |
| OCR | Tesseract 5.3.4 (`tesseract-ocr-eng`) in the image |
| Chats of the original MediBot | In the database: unsaved for six hours, saved for 365 days. The old SQLite file `MEDIBOT_DB_PATH` is taken over once at start |
| Watcher | `python deploy/watch.py`, beside the web server with `PREVENTVITAL_EMBEDDED_WORKER=1`, or the argument `watch`; better on another machine (`MONITORING.md`) |
| Language models | **None.** Production refuses every model provider other than `none`, `VITA_LLM_MODE=research` and `MEDIBOT_USE_OLLAMA=1` (`preventvital/config.py`) |

**Which application a container runs** (SEP-3): `START_APPLICATION` = `both` (default, as before), `preventvital` or `medibot`. MediBot needs its own settings ([list](../medibot/README.md#settings-of-medibot-on-its-own)), has no report worker, and uses the same database and safekeeping directory. Set `PREVENTVITAL_SAFEKEEPING_DIR` to a directory apart from the reports and give MediBot's container only that one. Run its hourly maintenance in its own container (argument `maintenance`); PreventVital's also ends old chats. The backup covers both; give it `MEDIBOT_DATA_KEYS` too, or its check fails. Give each its own host name. Way back: `both` with both data keys.

**MediBot's own database role** (SEP-4). Needed before MediBot runs alone in production; the joint start needs none. Once, with PreventVital's database address:

```sql
CREATE ROLE medibot LOGIN PASSWORD 'a long random password from the secret store';
```

```bash
flask --app preventvital_app preventvital medibot-access --role medibot
```

It says "exactly the rights of governance/database_access.json" or names every difference (exit code 1). `--check` only compares. Then set `PREVENTVITAL_MEDIBOT_DATABASE_ROLE=medibot` for PreventVital and for the restore tool, so that `migrate` and a restore give the rights again, and give MediBot `MEDIBOT_DATABASE_URL=postgresql://medibot:…@host/database`. Update PreventVital first: only its `migrate` changes tables.
MediBot does not start when its role can do more than the list, and `/api/ready` says `database_access_incomplete` when it can do less.

## 2. Required configuration (environment variables only)

Secrets are set in the hosting provider's secret store. **Never commit them, and never put them in `render.yaml`.**

| Variable | Secret? | Value |
|---|---|---|
| `PREVENTVITAL_ENV` | no | `production` (set in the image). There is no default: without it nothing starts |
| `DATABASE_URL` | yes | PostgreSQL URL from the managed database |
| `PREVENTVITAL_SECRET_KEY` or, as before, `MEDIBOT_SECRET_KEY` | yes | 64+ random characters; fewer than 32 are refused (`python -c "import secrets;print(secrets.token_urlsafe(64))"`) |
| `PREVENTVITAL_DATA_KEYS` | yes | Comma-separated Fernet keys, newest first (`python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"`) |
| `PREVENTVITAL_BACKUP_KEY` | yes | A **different** Fernet key, kept somewhere other than the data keys (see `BACKUP_AND_RECOVERY.md`) |
| `PREVENTVITAL_LEDGER_KEY` | yes | A third Fernet key for the encrypted copies of the list of deletions ([recovery](DISASTER_RECOVERY_RUNBOOK.md)) |
| `PREVENTVITAL_AUDIT_KEY` | yes | Random text that seals the audit log. Keep a copy away from the database. Without it the key comes from `MEDIBOT_SECRET_KEY`, and older seals cannot be checked after that is changed |
| `PREVENTVITAL_PUBLIC_BASE_URL` | no | The public `https://` address without a path. Links in account mail start with it. Required |
| `PREVENTVITAL_SMTP_HOST`, `_PORT`, `_FROM` | no | Mail service, port (`587`) and sender address. Host and sender are required: without mail nobody can register or recover an account |
| `PREVENTVITAL_SMTP_USER`, `_PASSWORD` | yes | Credentials of the mail service, if it needs them |
| `PREVENTVITAL_SMTP_SECURITY` | no | `starttls` (default) or `tls`. The certificate is always checked. `local` works only for a mailbox on the same machine |
| `PREVENTVITAL_LAB_STORAGE_DIR` | no | `/data/lab_files` (must be absolute; production refuses a relative path) |
| `PREVENTVITAL_KNOWLEDGE_DIR` | no | `/data/knowledge_index` |
| `MEDIBOT_DB_PATH` | no | `/data/medibot_chat.db` (set in the image) |
| `PREVENTVITAL_TRUSTED_PROXY_COUNT` | no | `1` behind one HTTPS-terminating proxy (Render), so client IPs and HTTPS are read correctly |
| `PREVENTVITAL_ILLUSTRATION_POLICY` | no | `off` (forced in production: the 9 illustrations are not clinically reviewed) |
| `PREVENTVITAL_SERVICE_SUSPENDED` | no | Emergency stop at the server: anything but `0` or `no` leaves only emergency help, accounts and own records |
| `PREVENTVITAL_PILOT_MODE` | no | `off`. Production accepts nothing else; `synthetic` is for tests with invented people |
| `PREVENTVITAL_PILOT_CONTACT` | no | Whom a participant can contact, one line. Shown to participants only; empty: "No contact is set on this server." |
| `PREVENTVITAL_UI_TRANSLATION_POLICY` | no | `off` (forced in production: the Hindi and Telugu menu text is a draft without a qualified review) |
| `PREVENTVITAL_EMERGENCY_MODEL_DIR` | no | `/opt/models/emergency` (set in the image). The image build downloads this 90 MB model from Hugging Face and checks its checksum. Without the model the container does not start, and `/api/ready` answers 503 with `emergency_model_unavailable` if it is lost later. Production cannot switch it off |
| `PREVENTVITAL_CLINICAL_APPROVAL_MAX_AGE_DAYS` | no | `365` (default). Days until a clinical approval or a release-gate decision expires; 1 to 365, so it can be shortened only. **[CLINICAL] [SPEC]** |
| `PREVENTVITAL_LOG_FORMAT` | no | `json` (set in the image) |
| `WEB_CONCURRENCY`, `GUNICORN_TIMEOUT` | no | `1`, `120`. Each web process needs about 1.2 GB with the full library (`CAPACITY.md`) |
| `PREVENTVITAL_KEY_FILE`, `PREVENTVITAL_KEY_WRAPPER` | no | Wrapped data keys instead of `PREVENTVITAL_DATA_KEYS` (`KEY_MANAGEMENT.md`) |
| `<NAME>_FILE` | no | Path of a file that holds the secret `<NAME>`, for every secret in this table |
| `PREVENTVITAL_SAFEKEEPING_DIR` | no | Outside the database server: list of deletions and copies of the audit seals |
| `PREVENTVITAL_LAB_FILE_STORE` | no | `disk` (default) or `database`. Several instances need `database` |
| `PREVENTVITAL_METRICS_TOKEN`, `PREVENTVITAL_ALERT_WEBHOOK_TOKEN` | yes | `MONITORING.md` |

## 3. First deployment (Render, using `render.yaml`)

`render.yaml` describes one web service (Docker, `standard` plan because web server and worker need about 400 MB at rest, more while reading a scan, 1 instance, 10 GB disk at `/data`,
health check `/api/ready`) and one PostgreSQL 16 database (`basic-256mb`). Plan names and prices must be confirmed
by the operator in Render's dashboard; they were not checked against a live account. **[SPEC]**

1. Create the Blueprint from the repository. Render asks for the `sync: false` values: `PREVENTVITAL_DATA_KEYS`,
   `PREVENTVITAL_BACKUP_KEY`, `PREVENTVITAL_PUBLIC_BASE_URL` (the service's public `https://` address) and the mail service
   (`PREVENTVITAL_SMTP_HOST`, `_USER`, `_PASSWORD`, `_FROM`). If one is missing, the log names it and the server does not start. Render
   generates `MEDIBOT_SECRET_KEY` itself (`generateValue: true`); `DATABASE_URL` comes from the database. (Corrected
   at final verification: this step previously listed `MEDIBOT_SECRET_KEY` as operator-entered.)
2. Store copies of the data keys and the backup key **outside Render** (two people, separate places). Losing the
   data keys makes every stored report unreadable; there is no recovery.
3. Deploy. The entrypoint runs the migrations to revision `0023`, then starts the web server, the report worker and the hourly maintenance.
4. Check: `curl https://<host>/api/ready` returns `{"status":"ready"}` with `database.revision` `0023`,
   `encryption` `ok`, `report_storage` `ok`.
5. Check headers: `curl -I https://<host>/overview` shows `Strict-Transport-Security`, `Content-Security-Policy`
   (no `unsafe-inline` scripts), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`.
6. Check `https://<host>/static/illustrations/heart.webp` returns 404.
7. Load the knowledge corpus (administrator shell): `flask --app app preventvital knowledge import-corpus`. Every
   source is imported `pending_review`. Until sources are reviewed **and** the release gates are passed, both assistants
   withhold medical content; emergency replies with 112 and Tele-MANAS 14416 always work. The original MediBot content needs
   `flask --app app preventvital knowledge import-medibot`, otherwise there is no record that could be reviewed.
8. Create the first administrator: `flask --app app preventvital create-admin` (roles are never assignable through registration).
   It prints a **setup code**. The administrator signs in with the password, enters the setup code, scans the picture with an
   authenticator app and stores the ten recovery codes. Create a second administrator, so that one can help the other after a lost
   phone. Hand over setup codes in person, never by mail. **[SPEC]** how the identity is checked.
9. Run a backup and a restore rehearsal (`BACKUP_AND_RECOVERY.md` §3) and record the result.
10. Record the deployment in the change log with the image digest, the migration revision and the check results.

## 4. Upgrades

1. Take a backup and `verify` it (`BACKUP_AND_RECOVERY.md`).
2. Deploy the new image. Migrations run at start. Every migration has a downgrade, tested on SQLite and PostgreSQL
   (`tests/foundation/test_migrations.py`), but **roll back by restoring the backup**, not by downgrading a live
   database with patient data.
3. Check `/api/ready`. Readiness reports `migrations_pending` if the database is behind the code.
4. **From a version before revision `0021`:** staff cannot sign in until each has a setup code:
   `flask --app app preventvital reset-second-factor --email <staff address>`. Patients sign in once more.
5. **From a version before revision `0023`:** reading of reports, health tracking and saving of chats are closed until their release gates have passed, and reviewers have to be verified again
   ([governance correction](../quality/CLINICAL_GOVERNANCE_CORRECTION.md), section 7).
6. **From a version before revision `0022`:** run `flask --app app preventvital knowledge reindex` once. Until then search uses words only. The old folder
   of ChromaDB in `/data/knowledge_index` is not used and can be deleted after a look at it. Everyone starts one new unsaved chat.

## 5. Health endpoints

| Endpoint | Meaning | Use |
|---|---|---|
| `GET /api/health` | The process answers | Container `HEALTHCHECK` (liveness) |
| `GET /api/ready` | Database reachable at the code's migration revision; encryption keys work; report storage present, marked, private, writable, with free space, sampled files present and readable with the current keys | Load balancer / Render health check. 503 with a `code` when not ready |

Readiness codes: `database_unreachable`, `migrations_pending`, `encryption_unavailable`, `storage_missing`,
`storage_marker_missing` (new or wiped volume attached to an existing database), `storage_permissions_too_open`,
`storage_unwritable`, `storage_low_space`, `stored_files_missing`, `data_key_mismatch`.

## 6. Logging

JSON lines to stdout: time, level, logger, message, request id, method, **route pattern**, status, duration. No query
strings, bodies, report contents, names, emails or record IDs (`tests/integration/test_operations.py::test_access_log_and_json_format_hold_no_personal_data`).
Retain platform logs for the shortest period that supports incident response. **[LEGAL]**

## 7. What was verified (local container, 2026-12-17)

* Image built from `Dockerfile` (Ubuntu 24.04, Python 3.12.3, Tesseract 5.3.4, pg_dump 16.16): 1.77 GB, runs as uid
  10001, no build certificate left in the image.
* Production mode on PostgreSQL 16: `/api/ready` ready at `0012`; security headers present; illustrations 404; JSON logs.
* Restart keeps data and readiness. A fresh container on an **empty** volume against the same database: 503
  `storage_marker_missing`. Started with a wrong data key: 503 `data_key_mismatch`.
* PostgreSQL stopped: `/api/health` 200, `/api/ready` 503 `database_unreachable`, original MediBot chat still 200;
  recovered when PostgreSQL restarted.
* Backup, verify and restore rehearsal inside the container (`BACKUP_AND_RECOVERY.md` §5).

**Not verified:** a real HTTPS certificate, Render's proxy and disk behaviour, a managed PostgreSQL service, network
latency, more than one instance, and load beyond the measurements in `PHASE13_INTEGRATION_DEPLOYMENT.md` §8.

## 8. What the repository owner or operator must provide (final verification, 2026-12-17)

Nothing below exists yet; none of it was invented or provisioned in this work. A local container run is not a
public deployment.

| Item | Why | Who |
|---|---|---|
| Review and merge of all pull requests, in order, with merge commits (`docs/quality/INTEGRATION_PLAN.md`) | Security fixes are at the top of the stack, so earlier stages must not be deployed | Repository owner |
| A Render account (or another host) and approval of the cost of a paid web service with a persistent disk and a paid PostgreSQL 16 database | Report files must not live on an ephemeral disk; free databases expire | Owner (budget decision) |
| Confirmation of plan names, prices and region in the provider's dashboard | `render.yaml` plan names were not checked against a live account **[SPEC]** | Operator |
| `PREVENTVITAL_DATA_KEYS` and `PREVENTVITAL_BACKUP_KEY`, generated by the operator, with offline escrow held by two named people | Losing the data keys makes stored health data unrecoverable | Owner + operator **[LEGAL]** custody decision |
| The public `https://` address (`PREVENTVITAL_PUBLIC_BASE_URL`) and, if used, a custom domain and its DNS | Links in e-mails and absolute URLs | Operator |
| An outgoing e-mail service (SMTP) with its settings | **Required since audit package 2**: registration and password recovery go by mail, and production does not start without it. `render.yaml` asks for the values | Owner (choice of service) + operator |
| A WAF or address limits in front of the service | Phase 24 added an application limit (120 changes per minute per address); it cannot stop a distributed flood | Operator |
| A decision on backup schedule, off-platform storage, RPO and RTO | Not agreed (`BACKUP_AND_RECOVERY.md`) | Owner |
| Security reviewer sign-off on S13-8, S13-10 (one unfixed dependency advisory, Pillow) | Release condition | Independent security reviewer |
| DPDP legal review of notices, retention and breach handling | Notice wording is a draft **[LEGAL]** | Owner's legal adviser |
| Clinical review before enabling any clinical capability or illustration | Release gates stay closed without it | Clinical safety lead and clinical reviewers |

After deployment the operator should run §3 steps 4–10 and record: image digest, migration revision, readiness
output, header check, a backup with `verify`, a restore rehearsal into a separate database, and a rollback drill
(restore into a new database and point a new deployment at it).

## Security monitoring (Phase 24)

* `flask --app app preventvital security-status` prints counts and alerts and exits with 1 on an error-level alert. Administrators
  see the same at `/api/v1/admin/security/status`. No names, addresses or record ids are shown.
* `maintenance` writes `security.alert <code>` to the log. **Nobody is notified until the operator connects these lines to the
  platform's alerting.**
* `audit_log_changed`: treat as a security incident. `reports_waiting`: check the worker. `unlinked_files`: review by hand; files are
  never deleted automatically, because after a restore they may be newer, valid reports.
* The weekly GitHub workflow `scheduled-checks` (source retractions, advisories) runs only from the default branch.

## 9. Release, rollback and cost (Phase 25)

**Not deployed.** These steps were run on local containers only. Costs, hosts, release files and gates in newer form: [Phase 17](phase17/HOSTING_AND_COSTS.md),
[strategy](phase17/INTEGRATION_AND_RELEASE.md). **Rebuild the image at least monthly** for the updates of the system.

**Release.** Build the image from a merged commit and record the commit, image digest and database revision. The version label still
reads `0.13.0 R1-rc.1` until the owner names a release. The commit tells builds apart: pass it when building, and `/api/ready` shows
it as `commit` (Render sets it by itself). `null` there means the build did not name it.

```bash
docker build --target preventvital --build-arg GIT_COMMIT=$(git rev-parse HEAD) -t preventvital:release .
```

```bash
docker build --target medibot --build-arg GIT_COMMIT=$(git rev-parse HEAD) -t medibot:release .
```

Each application is released on its own (SEP-6): own image, own version in `preventvital/version.py`, own tag, own list in
`governance/release_eligibility.json`. `python tools/release_check.py <application> --commit <sha>` must print no reason first; today
it prints eleven for each. `python tools/check_release_identity.py --application <application>` compares the label of the image, the health page, the commit and a tag on it. Then follow
sections 3 to 5.

**Rollback.**

1. Stop the service. Keep the database and disk as they are.
2. If the new version wrote no data, start the previous image. It reports `migrations_pending` when the database is newer than the code.
3. Otherwise restore the backup taken before the upgrade into a **new** database and a new disk, and start the previous image there.
4. **A restored database is closed** until the steps of the [recovery runbook](DISASTER_RECOVERY_RUNBOOK.md) are done. An image from before Phase 17 does not know this
   lock: keep the network closed and finish the recovery with the current version first.
5. Data entered after that backup is lost. Tell the people affected.

Migrating down to `0014` and back worked with synthetic data, but a downgrade deletes the tables that later phases added.

**Drill of 2026-12-23** (3 synthetic people): backup, loss of database and disk, restore, key rotation, refusal of the old key. The
service was ready 16 s after the restore began. Repeat it on the real platform with real sizes before relying on it.

**Cost estimate [SPEC].** Render's price page (<https://render.com/pricing>, read through a search result on 2026-12-23, so confirm it):
web service with 2 GB USD 25 per month, disk USD 0.25 per GB (10 GB: 2.50), smallest paid database USD 6 plus USD 0.30 per GB of
storage. **About USD 34 per month**, without taxes, traffic, off-platform backups, e-mail or a firewall. No language model is used, so
there is no cost per question. Reviewers, a penetration test and legal advice are not included and will cost far more.

## 9. Two or more instances (audit package 6)

Tested on one machine with two web instances, one report worker and PostgreSQL 16 (`docs/evaluation/package6_operations.json`). Not tested on a hosting platform.

1. All instances get the same database, `MEDIBOT_SECRET_KEY`, audit key and data keys (or key file).
2. `PREVENTVITAL_LAB_FILE_STORE=database`, and `PREVENTVITAL_SAFEKEEPING_DIR` on storage that is not the database server.
3. Run the image as `web` twice or more, `worker` once or more, `maintenance` once, and `watch` on another machine. Set `PREVENTVITAL_EMBEDDED_WORKER=0`, and
   `PREVENTVITAL_SKIP_MIGRATE=1` on all web instances except one.
4. The load balancer asks `/api/ready` and repeats a request to another instance only when the first one could not be reached.
5. **Update without a stop:** start a new instance, wait for `ready`, stop an old one with SIGTERM (it finishes its requests), repeat. A migration that old code cannot
   read needs a stop.

| Failure | Measured |
|---|---|
| One instance stopped for an update | 120 requests, 0 failed |
| One instance killed | 113 requests, 0 failed; a new one took visitors after 4.6 s |
| Report worker killed while reading | the report was read 3.3 s after the restart |
| Database stopped | emergency answers and the original chat worked; signed-in pages answered 503 with 112; normal 0.2 s after its return |

The database remains a single point of failure. A managed database with a standby is a decision of the owner **[SPEC]**.
