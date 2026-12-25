# Correction: deletions and withdrawn consents after a restore

2026-12-25. Finding P-1 of [Phase 16](PHASE16_REGULATORY_READINESS.md), known limitation 172, hazard HAZ-079. The owner decided on this correction ("Correct backup gap"). No release gate, medical function or approval changed. Synthetic data only. This is no
statement of legal compliance.

**Before.** A backup holds what people delete after it was made. After a restore only accounts and conversations were deleted again. The finding named reports, readings and consents; reading every way to delete showed more: lifestyle entries, goals, own and family
history, care notes, program enrolments, the profile, and leaving a pilot.

**Now.**

| Part | What it does |
|---|---|
| `preventvital/privacy/ledger.py` | One line per deletion, numbers only, outside the database. Fourteen kinds instead of three |
| `flask preventvital maintenance` | Two new steps: withdraws consents again, with the data they covered, then deletes single records again, with what was computed from them |
| `tools/backup.py restore --erasure-ledger` | Keeps every kind of line; before, a kind it did not know was dropped without a word |

Details that matter:

* A **profile** uses the number of its account and can be made again. Its line holds the time, and a newer profile stays. Maintenance runs every hour, so this protects people without any restore.
* A **consent** replaced by a newer notice is still the granted one in an old backup. Every version is therefore on the list.
* A deletion that the database undid is **no longer written** to the list. Before, the next successful change in the same session could have written it.
* A test compares the list with all routes that delete. A new one fails until somebody decides about it.

**Checked** by a real backup, deletion and restore on SQLite and PostgreSQL: all kinds come back with the backup, are gone after maintenance, a second set of the same kinds is untouched, and a second run finds nothing
(`tests/integration/test_deletions_after_restore.py`).

**Still open** (limitation 172): single deletions made before this change; the newest lines if the list itself is lost, so copy it every day; corrections, roles, blocked accounts, exclusion by staff and passwords go back to the state of the backup; between the restore and
`maintenance` the data is there, so nobody may be let in before. The hazard stays open. The one-year rule (RG-B07) is a separate, undecided legal question.
