# Backup and disaster recovery

Tool: `tools/backup.py` (`create`, `verify`, `restore`, `rehearse`). Tests: `tests/integration/test_operations.py`.
**No live backup schedule is running anywhere**, because PreventVital is not deployed
(`DEPLOYMENT_RUNBOOK.md`). The results below come from synthetic data on local SQLite and PostgreSQL 16, and inside
the release-candidate container.

## 1. What must be recoverable

| Asset | Where it lives | How it is backed up |
|---|---|---|
| Database (accounts, consents, audit, reports, observations, assurance records, VITA conversations) | PostgreSQL | `pg_dump --format=custom --no-owner --no-privileges` inside the bundle. Health columns stay encrypted with the data keys |
| Original report files | `/data/lab_files`, or the database with `PREVENTVITAL_LAB_FILE_STORE=database`; encrypted with the data keys | Copied as stored (still encrypted) with the `.preventvital-store` marker |
| Data encryption keys (`PREVENTVITAL_DATA_KEYS`) | Hosting secret store | **Not in the bundle.** Kept offline by two named custodians. Without them, restored health data is unreadable |
| `MEDIBOT_DATA_KEYS`, if MediBot runs alone (SEP-3) | Hosting secret store | **Not in the bundle.** Same custody. Without them, chats written by it are unreadable; everything else is not affected. Give them to `tools/backup.py rehearse` and `restore` as well: the check then opens the chats too, and otherwise reports them as unreadable |
| Backup key (`PREVENTVITAL_BACKUP_KEY`) | Hosting secret store and offline | Not in the bundle. Must differ from every data key (the tool refuses otherwise) |
| Knowledge index | Table of the database, and a file in `/data/knowledge_index` | The table is in the bundle; the file is made again by itself |
| Saved MediBot chats | Database | In the bundle, encrypted. Unsaved chats (six hours) are left out |
| Rights of MediBot's database role (SEP-4) | Database | **Not in the bundle**, like roles and passwords. `restore` gives them again when `PREVENTVITAL_MEDIBOT_DATABASE_ROLE` is set (`"medibot_access": "given"`); on a new database server create the role first. Else run `preventvital medibot-access`. Until then MediBot stays closed except for emergencies |
| Key file (`PREVENTVITAL_KEY_FILE`) | Data volume | Copy it after every change of a key. Useless without the wrapping key or the recovery key (`KEY_MANAGEMENT.md`) |
| Deletions and copies of the audit seals | `PREVENTVITAL_SAFEKEEPING_DIR` | Copy the directory every day to other storage. It must be newer than the bundle that is restored |

## 2. Bundle format and protections

* tar of `database.pgdump` (PostgreSQL) or `database.sqlite3` (SQLite), `files/<32-hex>` and `manifest.json` (revision, row count per
  table, SHA-256 of every member, counts of referenced, missing and unreferenced files; no personal data).
* Encrypted with the backup key in 8 MiB Fernet frames (authenticated: any change fails), magic `PVBK1`.
  Written owner-only (0600) with a `.sha256` file of the ciphertext.
* Verify and restore check the outer checksum, every frame's authentication tag, tar member names (no absolute
  paths, `..` or links; extraction uses the `data` filter) and every inner SHA-256.
* Restore refuses a target database that already has tables, and a storage directory that already has files. It is
  for recovery into a **new, isolated** environment, never for overwriting a live database.
* After restore: revision equals the bundle's, row counts match, every file referenced by `lab_reports` exists and,
  with `PREVENTVITAL_DATA_KEYS` set, the keys decrypt every file and up to 50 non-empty values of **every encrypted
  column in the schema** (the same list key rotation uses, `preventvital.cli.rotation_targets()`: profiles, lab
  data, clinical evaluations, health profile, VITA conversations, assurance records). `rehearse` refuses to run
  without the data keys, because a rehearsal that cannot decrypt proves nothing about recovery.

## 3. Procedures

```bash
export PREVENTVITAL_BACKUP_KEY=...            # from the secret store; never typed into a shared shell history
python tools/backup.py create --out /secure/backups
python tools/backup.py verify /secure/backups/preventvital-backup-<timestamp>.pvbak
python tools/backup.py rehearse --out /secure/backups   # create + restore into a throw-away DB + validate + drop
```

**Client version policy.** The PostgreSQL client tools must match the server's **major version exactly**. The
tool asks the server for its version, then uses `/usr/lib/postgresql/<major>/bin/pg_dump` (and `pg_restore`) if it
is installed; otherwise the `pg_dump` on `PATH`, but only if `pg_dump --version` reports the same major version.
A missing client stops with "pg_dump is not installed: install postgresql-client-<major>"; a different version stops
with "pg_dump is version X but the server is version Y". Reason: a newer `pg_dump` writes settings an older server
rejects on restore (found in CI: a newer runner client against PostgreSQL 16), and an older one may not read a newer
server. The container ships `postgresql-client-16`; CI installs it from the PostgreSQL project's signed apt
repository. Connection failures report "cannot connect to the PostgreSQL database (check the URL, network and
credentials)" without the URL or password, and `pg_dump`/`pg_restore` failures report only their `error:` lines.

Recovery into a new environment (new empty PostgreSQL database and a new empty disk):

```bash
python tools/backup.py restore BUNDLE --database-url postgresql://.../pv_recovered --storage-dir /data/lab_files
```

Then deploy the image against the recovered database with the **same data keys** and follow [DISASTER_RECOVERY_RUNBOOK.md](DISASTER_RECOVERY_RUNBOOK.md): the database is closed.

Recommended schedule **[SPEC: to be set by the operator]**: daily `create` + `verify`, copied off-platform; a
monthly `rehearse`; managed-database point-in-time recovery enabled as a second layer. The recovery point objective
(RPO) and recovery time objective (RTO) have not been agreed. The measurements below are inputs to that decision,
not commitments.

## 4. Key rotation and key recovery

* `flask --app app preventvital rotate-encryption` re-encrypts profile fields, lab columns and every stored report
  file with the first (primary) data key. Put the new key first, keep the old key second, run the rotation, take and
  verify a new backup, then remove the old key. Since Phase 13 the file rewrite is atomic: an interrupted rotation
  leaves each file whole (old or new key), and rerunning the command finishes the job. Test:
  `test_key_rotation_reencrypts_files_atomically_and_old_key_can_be_retired`.
* **Older backups need the data keys that were current when they were made.** Keep retired data keys (offline)
  as long as backups made with them are retained.
* A wrong or missing data key is detected at start: readiness reports `data_key_mismatch` (tested in the container).
* If every copy of the data keys is lost, encrypted health data and report files **cannot be recovered**. This is
  intended. **[LEGAL]** The organisation must decide custody and retention.
* **Coverage.** Since the Phase 13 final verification, rotation covers every encrypted column in the schema (33
  columns: profiles, lab reports and observations, interpretations, Vital Score snapshots, risk and program
  evaluations, enrolments and activity, the health profile, VITA conversations and messages, assurance records) and
  every report file. `test_rotation_targets_cover_every_encrypted_column` fails if a new encrypted column is added
  without being added to rotation.

### Recovering from a failed or interrupted rotation

Rotation runs two database transactions: profiles first, then every other encrypted record. Report files are
rewritten during the second transaction, before it commits, each atomically (write to a temporary file, then
rename). So after a failure some files, and possibly the profiles, can already use the new key while other records
still use the old one; with both keys configured, everything stays readable.

1. **Keep both keys configured** (new first, old second). Do not remove the old key until step 4 succeeds.
2. If the command stopped (crash, timeout, database error): records in an uncommitted transaction keep the old key;
   some files and the profiles may already use the new key. Both keys open everything, so the service keeps working
   (`test_interrupted_database_rotation_leaves_every_value_readable_with_both_keys`).
3. Fix the cause and **run the rotation again**. It is safe to repeat: values and files already on the new key are
   re-encrypted again with the same key.
4. Check `/api/ready` (`data_key_mismatch` must be absent), take a new backup and `verify` it, then remove the old key
   and check `/api/ready` again. Keep the old key offline as long as older backups exist.
5. If the new key itself is wrong or malformed, the command refuses to start
   (`test_rotation_refuses_invalid_or_missing_keys`); nothing is changed.

## 5. Recorded results (2026-12-17, synthetic data)

| Test | Environment | Result |
|---|---|---|
| Round trip: create, verify, restore, validate | SQLite (pytest) | Passed. Bundle has no plaintext; 3 files (2 reports + marker); revision 0012; data key check failed 0 |
| Rehearsal with a disposable database (`pv_restore_*`, dropped afterwards) | PostgreSQL 16 (pytest, `PREVENTVITAL_TEST_POSTGRES_URL`) | Passed |
| Round trip of every kind of record: users, consents, audit, lab reports, observations and revisions, VITA conversations and messages, health observations, clinical rule drafts, incident reports, report files | PostgreSQL 16 server, client 16 (`tests/integration/test_backup_postgres.py`) | Passed: row counts equal, every encrypted value decrypts, files restored |
| Client selection: matching versioned client chosen; missing client; client 15 or 17 against server 16 | pytest with stand-in tools | Passed: chosen or refused with an install instruction |
| Connection failure | pytest | Clean message; no URL, user or password in the output |
| Wrong data key after restore | PostgreSQL 16 | Validation status `failed`; no row data in the report |
| Restore into the live source database | PostgreSQL 16 | Refused (not empty) |
| Corrupted PostgreSQL bundle | PostgreSQL 16 | Rejected; no data written |
| Rehearsal without data keys | pytest | Refused |
| Rehearsal inside the **final** image (`preventvital:r1-final`) | PostgreSQL 16 + `/data` volume | Passed. 50 tables, 12,476 rows, 10 report files; data key check decrypted 156 values, 0 failed |
| Key rotation of every encrypted column and file; old key then retired | pytest (`tests/integration/test_key_rotation.py`) | Passed: new key alone opens everything; old key alone opens nothing |
| Interrupted rotation, then rerun | pytest | Passed: all values readable with both keys; no temporary files left; rerun completes |
| Rehearsal inside the release-candidate container | PostgreSQL 16 + `/data` volume | Passed. 50 tables, 12,130 rows, 6 files; restore OK; data key check decrypted 29 items, 0 failed |
| Tampered bundle (one byte changed) | pytest | Rejected (checksum, then frame authentication) |
| Wrong backup key | pytest | Rejected |
| Restore into a non-empty database or directory | pytest | Refused |
| Backup key equal to a data key | pytest | Refused |
| Fresh container with an empty volume against an existing database | container | `/api/ready` 503 `storage_marker_missing` (data loss detected, not silently ignored) |

**Not tested:** restoring a production-sized database, restoring across PostgreSQL major versions, the hosting
provider's own snapshots or point-in-time recovery, and the time a full recovery takes on real infrastructure.

### Deletions after a restore (Phase 24, extended for limitation 172)

A backup still holds what people deleted or withdrew after it was made. The numbers of these records are kept in
`PREVENTVITAL_SAFEKEEPING_DIR/.erased-accounts` (without that setting: beside the report files), outside the database: accounts, conversations, reports,
readings, lifestyle entries, goals, own and family history, care notes, program enrolments, the profile, withdrawn consents and leaving a pilot. Never names or values.

**Since Phase 17 a restored database is closed** until these are done again and people looked at the result:
[DISASTER_RECOVERY_RUNBOOK.md](DISASTER_RECOVERY_RUNBOOK.md) has the steps. Encrypted copies of the list for another place: `tools/backup.py ledger-copy`.

**Not covered** (known limitation 172): deletions made before this list existed for their kind; deletions after the last copy of the list, if the list is lost; corrections, which go back to the state of the backup; blocked accounts and exclusion from a pilot. Changed passwords,
removed second factors and removed roles are on the list since Phase 17: an older password no longer works after a restore.

Tests: `tests/integration/test_deletions_after_restore.py` (SQLite and PostgreSQL) and
`tests/integration/test_operations.py::test_an_erased_account_stays_erased_after_restoring_an_older_backup`. Audit seals are
part of the database: after a restore, compare the newest seal with the copy in the platform log.

## 6. Disaster scenarios

| Scenario | Detection | Recovery |
|---|---|---|
| Report disk lost or replaced | `storage_marker_missing` / `stored_files_missing` (health check fails, platform keeps the old instance or stops traffic) | Restore files from the latest bundle into the new disk (restore to a new database and copy the `files/` set, or full restore) |
| Database lost | `database_unreachable` | Restore the latest bundle into a new database; accept loss since the last backup |
| Data key wrongly changed | `data_key_mismatch` | Put the correct keys back; nothing was re-encrypted |
| Backup key leaked | — | Generate a new backup key, make new backups, destroy old bundles; data stays protected by the data keys |
| Data key leaked | — | Incident (`INCIDENT_RESPONSE.md`); rotate data keys, then make new backups and destroy older bundles |
