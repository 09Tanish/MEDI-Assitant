# Data correction workflow (Phase 20, DQ-06, DQ-07, DQ-11)

## Correcting a confirmed result

`POST /api/v1/data-quality/observations/<id>/amendments` with `reason` (required), `expected_version` (required)
and any of `value`, `unit`, `test_id`, `sample_date`, `reference_range_text`.

1. The observation must be the caller's own and confirmed; otherwise 404 or 409.
2. `expected_version` must equal the current version, or 409 `version_conflict` with `current_version`. A unique
   `(observation_id, sequence)` constraint makes simultaneous writers fail safely (SQLite and PostgreSQL tests).
3. The new values are re-normalized with the existing lab normalizer; unsupported units, unknown tests, future dates
   and blocking warnings are refused.
4. A `lab_amendments` row stores before, after, changed fields, actor, time, reason (encrypted) and what was
   invalidated. The original extraction and the uploaded file are never changed.
5. Every current derived output linked to the observation is superseded: Vital Score snapshots, risk evaluations,
   program evaluations (and enrollment evidence) and stored lab interpretations. VITA reads current values on
   the next question (no cache).
6. The audit event records field names, version and invalidation counts only.

## Reviewing duplicates and conflicts

`GET /api/v1/data-quality/review` lists groups. A patient decision is **appended**:

| Group | Allowed decisions |
|---|---|
| duplicate upload / candidate | `confirmed_duplicate` (choose the value to keep), `distinct_measurements` |
| conflict | `conflict_kept_with_exclusion` (choose the value to keep), `distinct_measurements` |
| any reviewed group | `reopened` |

Nothing is deleted or averaged. Until a group is reviewed, duplicates count once and conflicts are excluded from
scoring, risk, programs, trends and statistics. The dashboard preselects no answer.

## Deletion, withdrawal, erasure

Deleting a report removes its amendments and every review item that mentions it. Withdrawing
`lab_report_processing` or erasing the account removes all Phase 20 records of the user.
