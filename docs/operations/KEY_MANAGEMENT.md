# Key management

Audit package 6, finding AUD-06-010. Code: `preventvital/core/keystore.py`, `preventvital/operations/keys.py`. Tests:
`tests/security/test_key_management.py`, `tests/integration/test_key_rotation.py`.

**State on 2026-12-24.** The architecture, the commands and the recovery path exist and are tested with synthetic data. **No key
management service is connected**: none was available, and none was bought. The `transit:` connection was tested against a local
imitation only. Who holds the keys is a decision of the owner **[LEGAL] [SPEC]**.

## 1. Which secrets exist

| Secret | Protects | If it leaks | If it is lost |
|---|---|---|---|
| Data keys | Every health value, report file, conversation | SEV-1; rotate (§4) | Health data is gone, unless the recovery key exists |
| Wrapping key | The data keys in the key file | With the key file: the same as the data keys | Start with the recovery key (§5) |
| Recovery key | The data keys, for one emergency | The same as the wrapping key | Make a new key file (`keys create`) |
| `PREVENTVITAL_SECRET_KEY` (earlier name `MEDIBOT_SECRET_KEY`) | Sessions, chat session keys | Change it: everyone signs in again | The same |
| `MEDIBOT_SECRET_KEY`, `MEDIBOT_DATA_KEYS` of a MediBot that runs alone (SEP-3) | Its sessions; chats | Change them; `flask --app medibot_app medibot rotate-encryption` | Open chats end; chats written with a lost data key are gone |
| `PREVENTVITAL_AUDIT_KEY` | The seal of the audit log | Somebody could forge seals; compare with the copies (§6) | Older seals cannot be checked |
| `PREVENTVITAL_BACKUP_KEY` | Backups | Make a new one, destroy old bundles | Old bundles cannot be read |

Each of them can come from a file instead of a variable: `<NAME>_FILE=/run/secrets/…`. A variable is visible to every process of
the container and often to the hosting dashboard. Production warns (`keys_in_environment`) while data keys are in a variable.

## 2. How data keys are kept

The **key file** (`PREVENTVITAL_KEY_FILE`) holds each data key twice, both times encrypted: once with the wrapping key (`main`) and once
with the recovery key (`recovery`). The file alone opens nothing. It lies on the data volume and in every backup.

The holder of the wrapping key is one setting, `PREVENTVITAL_KEY_WRAPPER`:

| Value | Wrapping key | Use |
|---|---|---|
| `file:/run/secrets/wrapping-key` | A secret the platform mounts as a file | Now, without any purchase. Whoever controls the server can read it |
| `transit:https://host/v1/transit/keys/preventvital` | Stays inside OpenBao or HashiCorp Vault. Token: `PREVENTVITAL_KEY_WRAPPER_TOKEN_FILE` | When the owner provides such a service. Its log then shows every use |
| Another service (AWS KMS, Google Cloud KMS, Azure Key Vault) | Inside that service | One class with `wrap` and `unwrap` in `keystore.py`; not written, because it could not be tested |

The application unwraps the keys at start and keeps them in memory. It does not start when that fails.

## 3. Set up

```bash
export PREVENTVITAL_KEY_WRAPPER=file:/run/secrets/wrapping-key   # PREVENTVITAL_DATA_KEYS is still set
PREVENTVITAL_KEY_FILE_NEW=/data/keys.json flask --app app preventvital keys create
```

The command prints the **recovery key once**. Two named people keep it offline, in two places. Then set `PREVENTVITAL_KEY_FILE`, remove
`PREVENTVITAL_DATA_KEYS`, restart, and check `/api/ready` and `flask --app app preventvital keys status`.

## 4. Rotation

A key has four states: `standby` (every instance can read with it), `active` (new data is written with it), `retiring` (reads only) and
`retired` (its material is removed). The order matters with several instances: no instance may write with a key that another cannot read.

1. `keys add`, then restart every instance.
2. `keys promote ID`, then restart every instance.
3. `flask --app app preventvital rotate-encryption`. It can be repeated after an interruption.
4. `keys status` shows 0 values left. Make and verify a new backup.
5. `keys retire OLD`. The command refuses while anything still needs the key.

How often is a decision of the owner **[SPEC]**; at once after a suspected leak. `keys rewrap` changes the wrapping key only and touches no
health data: use it when the wrapping key leaked and the key file did not, or to move to a key management service.

## 5. Recovery

When the wrapping key or its service is lost, the application cannot start. With the recovery key at hand:

```bash
PREVENTVITAL_KEY_FILE=/data/keys.json PREVENTVITAL_KEY_WRAPPER_NEW=file:/run/secrets/new-wrapping-key python -m preventvital.operations.keys
```

It asks for the recovery key on the terminal and wraps every data key with the new wrapping key. Rehearse this once with synthetic data before
the first real record, and record who did it. **[SPEC]** No person has done that rehearsal; the automated tests have.

## 6. Copies of the audit seals

Maintenance seals the audit log every hour and appends each seal to `PREVENTVITAL_SAFEKEEPING_DIR/audit-seals.jsonl`. It then compares all
copies with the database and raises `audit_seals_differ` when one was changed or removed. The finding asks for a copy **outside the server**:
point the directory at storage that this server can write and not change. **[SPEC]** No such storage exists yet.

## 7. What this does not do

* Keys are in the memory of the running application. Someone who controls that process can read them.
* A `file:` wrapping key on the same server protects backups and copies of the volume, not the server itself.
* Nobody outside this project has reviewed the design.
