# Security readiness assessment (DR-03)

> **Prepared by the developer. Nothing was deployed, bought or connected. No approval, no certification, no permission to deploy.**

**The developer reviewed the developer's own work. This is no penetration test and no certificate.** Details stay in
[ACCOUNT_SECURITY.md](../../security/ACCOUNT_SECURITY.md), [THREAT_MODEL.md](../../security/THREAT_MODEL.md) and
[RELEASE_SECURITY_REVIEW.md](../../security/RELEASE_SECURITY_REVIEW.md).

## 1. Areas

| Area | What exists | Evidence | Open |
|---|---|---|---|
| Sign-in and second factor | Argon2id, at least 12 characters, no hint whether an account exists; staff need an authenticator app before they see staff pages | `test_auth.py`, `test_account_security.py` | Patients have no second factor. Decision of the owner **[SPEC]** |
| Rights by role | Checked in the server on each address; staff roles cannot be registered | `test_access_sweep.py`, `test_authorization.py` | No own role for coordinator, analyst, safety officer |
| Dual clinical review | Two verified reviewers, never the author; expiry | `test_dual_review.py` | Whether a qualification is genuine (limitation 166); outside check RB-2 |
| Locks in production | 12 functions locked, 0 released; unreadable records count as locked | `test_capability_access.py`, `test_access_control.py` | Outside check RB-3 |
| Sessions | Kept in the database, revocable, `__Host-` cookie, end after a password change and after a restore (**new**) | `test_account_security.py`, `test_recovery_lock.py` | – |
| API | Each route has a rule; other people's records answer 404; changes need a token against forged requests | `test_access_sweep.py`, `test_api.py` (contract) | – |
| Limits | In the database, by account and address; places for requests (**new**) | `test_postgres_limits.py`, `test_admission.py` | A flood from many addresses needs the provider |
| Network | Only the web port is needed; a development server answers its own computer | `test_local_only.py` | No real network. **The database address is not checked for encryption** |
| Known flaws | Python and web packages in CI and weekly; high findings of the static analysis fail | `test_supply_chain.py`, `check_advisories.py` | One accepted advisory (Pillow, no corrected version); needs an outside opinion |
| Image | **New:** security updates of the system are installed at the build, and CI fails when one is missing | `tests.yml`, job `container` | Section 2 |
| Encryption | Fields, reports, backups, list of deletions; keys apart | `test_key_rotation.py`, `test_key_management.py` | Database disk: by the provider. No key service tried |
| Audit log | Sealed each hour, copies compared | `test_monitoring.py` | No storage that the server cannot change; no decision on 180 days and one year |
| Incidents | Playbooks, alerts, emergency stop, started again only by another administrator | `test_monitoring.py`, `test_access_control.py` | **Nobody is named**; no exercise with people |

## 2. Finding of this phase: old system packages in the image

The image that was built two days ago lacked **seven security updates** of Ubuntu: `dpkg`, `libc6`, `libc-bin`, `login`, `passwd`, `perl-base`, `libexpat1`. They came out after the
base image. Nothing had looked for them: the existing checks cover Python and web packages only. Corrected for new builds. Consequences for operation:

* **Rebuild and exchange the image at least monthly**, and at once after a serious advisory. An image that runs for months gathers flaws.
* The check lists missing *updates*. It does not show flaws without an update, nor `pg_dump` and `pg_restore`, which are copied by hand and are only as new as the
  build. A full scanner with a list of all flaws belongs to the release step; none was installed here, because the choice of such a program and its supply chain is a decision of its own.

## 3. New in this phase and what to attack

For the outside tester, in addition to the [validation plan](../../security/SECURITY_VALIDATION_PLAN.md):

1. Reach any record or sign-in while a restored database is locked. Open the lock with one person, an old list or a forged copy.
2. Fill all places with slow requests, then ask for help in an emergency.
3. Read or replace the encrypted copy of the list of deletions without its key.
4. Make the server believe that a restored snapshot is not restored.

## 4. Changing secrets

| Secret | How often **[SPEC]** | How | Effect |
|---|---|---|---|
| Data keys | Yearly; at once after a leak | [KEY_MANAGEMENT.md](../KEY_MANAGEMENT.md), section 4 | None for visitors |
| Backup key | Yearly | New key, new backup, check; old key as long as old backups | – |
| Key of the list copies | Yearly | New key, new copy, check | Old copies need the old key |
| Audit key | Only after a leak | Set a new one; keep the old one with the old seals | Older seals need the old key |
| `MEDIBOT_SECRET_KEY` | Yearly; after a leak | Exchange, restart | Everybody signs in again |
| Database, mail, metrics, alerts | Quarterly; when somebody leaves | At the provider, then restart | Short interruption |

Nobody has carried out these changes on a server. Rehearse them on staging.

## 5. Independent penetration test: still required

**Not done, not arranged, not replaceable by this page** (RG-B14, DA-19). Conditions before it is useful: a reviewed and fixed version, the chosen host with the real network, invented data,
a written permission of owner and host, two test accounts for each role. Scope: accounts, rights between people, staff functions, reading of files, chats, admission of requests, recovery lock, backups,
host settings. Accepted when every critical and high finding is corrected and tested again by the tester. Cost: [HOSTING_AND_COSTS.md](HOSTING_AND_COSTS.md), section 2.

**Result: ready to be tested on a private server with invented data. Not ready for patients.**
