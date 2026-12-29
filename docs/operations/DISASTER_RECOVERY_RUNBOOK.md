# Disaster recovery runbook (DR-02)

> **Prepared by the developer. Nothing was deployed, bought or connected. No approval, no certification, no permission to deploy.**

For the operator, when the database, the disk or the whole server is lost. Making backups: [BACKUP_AND_RECOVERY.md](BACKUP_AND_RECOVERY.md).
**Needed: two people.** One checks and confirms, another one opens.

## 1. What protects people during a restore

A backup holds what people deleted, withdrew and changed after it was made. So a restored database is **closed**. The restore tool writes a lock into the
database *before* it writes any data. While the lock is there:

| Works | Answers "not available" with 112 and 14416 |
|---|---|
| Emergency messages in the original chat and the symptom check; the check whether the program is alive | Everything else: signing in, own records, ordinary questions, staff pages, reading of reports |

If the program cannot read the lock, it counts as closed. No setting switches it off. Rows in the database that somebody edits by hand can: whoever has
that access is trusted.

**The lock opens only when all seven conditions hold at that moment:**

| # | Condition | Checked by |
|---:|---|---|
| 1 | The restore ended; every table and file is there | Program |
| 2 | Deletions since the backup are done again, with a list that is complete until after the backup | Program; a person confirms how old the list is |
| 3 | Withdrawn consents are withdrawn again | Program |
| 4 | Database, reports, keys and audit log are intact | Program |
| 5 | Staff accounts, their rights and second factors were looked at | Person |
| 6 | Nobody is signed in; old reset and setup codes do not work | Program |
| 7 | Clinical functions are stopped; approvals and reviewers were looked at | Program and person |

After the opening, accounts and own records work. **Clinical functions stay stopped** until an administrator starts them, as after an emergency stop. Then the release gates still decide.

## 2. Before it happens

| How often | What | Command |
|---|---|---|
| Day | Backup and check | `python tools/backup.py create --out DIR`, `verify BUNDLE` |
| Hour, at least day | Encrypted copy of the list of deletions and the audit seals, **to another account than the backups** | `python tools/backup.py ledger-copy --out OTHER_DIR`, `ledger-verify COPY` |
| Month | Restore of a backup into a throw-away database | `python tools/backup.py rehearse --out DIR` |
| Quarter | This whole page with invented data, by the people on duty | section 3 |

Keys: data keys, backup key, audit key and `PREVENTVITAL_LEDGER_KEY`, each different, offline with two people. The program does not copy anything to another
place by itself: the operator sets up the schedule and the storage. Alerts tell when a step is overdue ([MONITORING.md](MONITORING.md)).

**Second storage for the list of deletions**

* Another account or provider, writing allowed for the server, deleting not (versions or a retention lock), reading for two named people.
* A copy holds record numbers, kinds and times, no names, values or addresses. It is still data about people. **[LEGAL]** How long it is kept is undecided. It must be
  kept at least as long as the oldest backup, or that backup must not be restored.
* Losing the list means: deletions since the backup are unknown. Then the server stays closed; section 5.

## 3. Steps

**0. Close the old server.** Stop it or take it from the network, so that nobody writes into two databases. Show `deploy/maintenance.html` at the provider: it names 112
and 14416 and loads nothing. *A provider's health check takes a locked server out of traffic, so visitors see the provider's page, not the program's.*

**1. New, empty and closed place.** New database, new volume, access only for the operators' addresses. Use the same or a newer version of the program as the one that made the
backup. **Versions before Phase 17 do not know the lock: never start one of them with this database on an open network.**

**2. Get the newest files.** The last checked backup and the newest list of deletions: `.erased-accounts` from the old safekeeping volume when it survived, else the newest
`.pvledger` copy.

**3. Restore.**

```bash
python tools/backup.py restore BUNDLE --database-url URL --storage-dir /data/lab_files --erasure-ledger LIST
```

It must report `"locked": true` and no failed check. If it fails, start again with another empty database.

**4. Start the program** with the new database, a new `PREVENTVITAL_SAFEKEEPING_DIR` and the same keys. `/api/ready` answers 503 with `recovery_in_progress`. That is right. MediBot, when it runs alone, gets the same new address (with its own role), the same new directory and is closed by the same lock; its role has no rights until they are given again ([backup](BACKUP_AND_RECOVERY.md)).

**5. Do the deletions again.**

```bash
flask --app app preventvital recovery reconcile --erasure-ledger LIST
```

**6. Look at the lists.**

```bash
flask --app app preventvital recovery status
```

It prints the seven conditions and up to four lists, each with a code:

| List | Question for the person |
|---|---|
| `deletions` | Is the list newer than the last moment when the old server worked? What was deleted in between is unknown |
| `staff` | Does each account belong to somebody who still works here, with these rights? Did somebody leave after the backup? |
| `release` | Was an approval or a reviewer withdrawn after the backup? It is valid again here |
| `database` | Only when the lock found the restore itself: how old is this database? |

Staff cannot sign in now. Take away a wrong right like this:

```bash
flask --app app preventvital recovery remove-staff ACCOUNT --by "Full Name"
```

An approval that should not count: do not open, or open and leave the clinical functions stopped until it is withdrawn. Then confirm each list with its code. A changed list needs a new confirmation.

```bash
flask --app app preventvital recovery confirm staff --by "Full Name" --code CODE
```

**7. Another person opens.**

```bash
flask --app app preventvital recovery open --by "Full Name"
```

**8. Afterwards.** Check `/api/ready`, sign in as a test person, open the network, remove the maintenance page. Tell people what was lost since the backup: new
records, corrections, and requests to delete their account that they had cancelled. Ask staff without an authenticator app to set it up again. Write the incident record.
Start clinical functions last. Make a new backup at once.

## 4. How much is lost, how long it takes

| | Proposal **[SPEC]** | What decides it | Measured on the test machine |
|---|---|---|---|
| Lost data (RPO) | 24 hours with daily backups; minutes with point-in-time recovery of the provider | Schedule of backups | – |
| Lost deletions (RPO of the list) | 1 hour, better none | Copy of the list each hour; a surviving safekeeping volume loses nothing | – |
| Time until open (RTO) | 4 hours | People: noticing, deciding, reading the lists | **55 seconds** of machine time with the library and 20 people: restore 3, start 28, deletions 2, checks and opening the rest |

The steps of the machine take about a minute; the rest is people, a new server and copying. **The proposal is not agreed, and no real person has tried it.** 24 hours of lost
health entries may be too much for a pilot: a clinician has to say.

## 5. When something is missing

| Situation | What happens | Step |
|---|---|---|
| No list, or older than the backup | Condition 2 stays open, the server stays closed | Search all copies. If there is none: **do not open.** Owner and data-protection lawyer decide, for example to ask everybody before their data is shown. No command skips this |
| Missing report files | Condition 4 | Files from the backup; else tell the people affected |
| Wrong data key | Condition 4 | The keys that were valid at the time of the backup |
| Audit log does not match | Condition 4 | Security incident ([INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md)) |
| The provider restored a snapshot or a moment in time | The program compares the newest seal of the audit log with its copies outside the database and closes itself, at the first request and every 10 minutes | Continue at step 5 |
| Rollback to an older version of the program | It does not know the lock | Section 3, step 1; keep the network closed |

## 6. What this does not solve

* **Deletions of single items before pull request 41** are in no list. After restoring a backup of that time they come back and nobody can see it.
* A snapshot that is younger than one interval of the seals (one hour) is not noticed. Without a separate safekeeping volume no snapshot is noticed.
* The names typed in steps 6 and 7 are not checked. Two different names do not prove two people.
* Changed e-mail addresses, corrections, own settings and cancelled deletion requests go back to the state of the backup. A cancelled request is carried out if its day has passed.
* How long lists, backups and logs may or must be kept is undecided; from May 2027 a rule asks for one year (known limitation 174) **[LEGAL]**.
* Tested with invented data on one machine. No provider's snapshot, no other region and no database of real size was tried.

Tests: `tests/integration/test_recovery_lock.py`, `tests/integration/test_deletions_after_restore.py`. Drill with real processes: `tools/recovery_drill.py`.

## The list of deletions is gone, but the database is not

The alert `ledger_missing` says so. Every line is also in the database since 2026-12-28.

1. Make sure that the database was **never** put back from a backup or a snapshot. If it was, or nobody knows, use the newest encrypted copy with `recovery reconcile`.
2. Write the file again. The program refuses when the database is locked or does not know every deletion.

```bash
flask --app preventvital_app preventvital recovery rebuild-list --database-was-not-restored
```

3. Run `maintenance` and make a new encrypted copy.
