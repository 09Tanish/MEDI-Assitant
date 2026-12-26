# Infrastructure architecture (DR-01)

> **Prepared by the developer. Nothing was deployed, bought or connected. No approval, no certification, no permission to deploy.**

## 1. Four environments

| | Research demonstration | Private staging | Controlled clinical (future) | Production (future) |
|---|---|---|---|---|
| Purpose | Show and try with invented people | Try installation, restore, load and security | A pilot after all approvals | Public service |
| People and data | Invented only | Invented only | Invited participants | Real |
| Where | One computer, `127.0.0.1` only | One server, access list or VPN | Own account and server in the place that the lawyer names | As the pilot, two instances or more |
| Mode | `development` or demonstration, SQLite | `production`: every medical function locked | `production` | `production` |
| Medical functions | Visible, marked as unreviewed | Locked | Only what is approved | Only what is approved |
| Allowed today | **Yes** | Needs the owner's decision and a host | **No** | **No** |

A development server refuses every other computer, also behind a proxy (`preventvital/local_only.py`). To show the unlocked demonstration to somebody
elsewhere, share the screen or let them use the computer; do not weaken this check.

## 2. Parts of a server installation

```
Internet ── provider: HTTPS, protection against floods, page for faults (deploy/maintenance.html)
              │
        web container (1 process, 4 threads) ×1 or more      ← only this one is reachable from outside
              │ private network
   ┌──────────┼───────────────┬───────────────────┐
PostgreSQL 16   report worker   maintenance        safekeeping volume: list of deletions, copies of the seals
              (no address of their own)
Elsewhere:  watcher · encrypted backups · encrypted copies of the list of deletions · data keys (two holders)
```

Everything runs from one image. `render.yaml` describes the smallest form: web, worker, maintenance and watcher in one container, one disk, one database.
Its limits: the watcher dies with the container; one instance only; a restart interrupts the service.

## 3. Requirements

| Topic | Requirement | State |
|---|---|---|
| Container | Not root, no capabilities, no new rights, limits on memory (3 GB) and processes (256); fails to start without the emergency model or with incomplete settings | Checked in CI |
| PostgreSQL | Version 16, `UTF8`, reachable from the private network only, point-in-time recovery on, a user without superuser rights. Add `?sslmode=verify-full` (with the provider's certificate) or at least `?sslmode=require` to the address when the connection leaves the private network. **The program does not check this** | To be set up |
| Connections | 20 for each web process, about 5 for worker, maintenance and commands. Database limit above the sum, with 10 in reserve | Measured, see [PERFORMANCE.md](PERFORMANCE.md) |
| Storage | Reports on an encrypted volume or in the database; `PREVENTVITAL_SAFEKEEPING_DIR` on another volume than the database | Volume loss is noticed at `/api/ready` |
| Network | Only port 443 open. Database, worker, metrics and administration not from outside. Outgoing: mail, alerts, backups; the library is not fetched in production | No real network tested |
| HTTPS, domain | Certificate by the provider, renewed by itself; one address in `PREVENTVITAL_PUBLIC_BASE_URL`; `PREVENTVITAL_TRUSTED_PROXY_COUNT` equal to the real number of proxies, or addresses of visitors can be forged. Mail domain with SPF, DKIM and DMARC | To be set up |
| Place | Data, logs and backups as the lawyer decides (RG-B10): logs in India for 180 days | Undecided |

## 4. Secrets

| Secret | Kept where | Not together with |
|---|---|---|
| `PREVENTVITAL_DATA_KEYS` or key file and wrapping key | Secret store of the host; offline with two people | Backups |
| `PREVENTVITAL_BACKUP_KEY` | Secret store; offline | Data keys, backups |
| `PREVENTVITAL_LEDGER_KEY` (new) | Secret store; offline | Data keys, backup key; the program refuses equal keys |
| `PREVENTVITAL_AUDIT_KEY` | Secret store; offline | Database |
| `MEDIBOT_SECRET_KEY`, database, mail, metrics and alert tokens | Secret store | – |

Each secret may come from a mounted file (`<NAME>_FILE`). No secret in the repository, the image, `render.yaml` or a chat. Other values in each environment.
How to change them: [SECURITY_READINESS.md](SECURITY_READINESS.md), section 4.

## 5. Keeping environments apart

* Own account or project at the host, own database, volumes, keys, mail sender and address for each. **Never a copy of real data in staging.**
* Production refuses: the demonstration, synthetic rules, unreviewed sources and pictures, language models, pilot mode, weak or equal keys.
* Another person than the developer holds the keys of the clinical environment.
* The software cannot notice that two servers share a database by mistake. Check the address of the database during installation, by two people.

## 6. Size

| | Staging | Pilot (at most 20 people at once, assumption) | Production |
|---|---|---|---|
| Web and worker | 1 × 2 CPU, 4 GB | 1–2 × 2 CPU, 4 GB | 2 or more × 2 CPU, 4 GB, worker apart |
| Database | 1 GB memory, 10 GB | 2 GB with a standby, 20 GB | 4 GB or more with a standby, sized by measurement |
| Backups | 7 days | 30 days, second place **[LEGAL]** | as the lawyer decides |

Web process and worker used 0.7 GB at rest and the web process alone 1.2 GB under load, so 2 GB leave little reserve (measured); `render.yaml` still uses this plan. **[SPEC]** All sizes are the developer's
proposals from a test machine, not from a real host.
