# Evidence review workflow (Phase 18B, I12)

Status: **implemented and technically verified. No review has been performed and nothing is approved.** No reviewer
credential exists in any committed data.

## Reuse

The workflow extends the Phase 9B assurance package (`preventvital/assurance/`): review items, two-reviewer
consensus, audit events and release gates. Phase 18B adds reviewer credentials, assignments, workflow states,
retirement, package loading and staleness detection (`preventvital/assurance/workflow.py`, migration 0014).

**Since 2026-12-25 (`CHG-2026-046`):** production accepts a content only with a finished review by two verified, independent people for exactly that content. A qualification needs
full name, register number, subjects and an end date; every decision needs one. Rules: [governance correction](../quality/CLINICAL_GOVERNANCE_CORRECTION.md), section 2.

## States

`pending → assigned → under_review → approved | revision_required | rejected`, and `retired` (superseded content).

* **Verified qualifications.** An assignment requires a `verified` reviewer credential whose scope covers the item
  type. Credentials are verified by an administrator; nobody can verify their own, a clinician cannot verify
  credentials, and a revoked credential stops counting at once.
* **No self-approval.** The administrator who submitted the item cannot be assigned to it or review it.
* **No bypass of release gates.** An `approved` item records reviewer consensus on one content version
  (`approved_review` reference `<type>:<key>:v<n>`). It does not release a capability: guideline activation,
  terminology activation and illustration release each check for an approved review **and** the release gates still
  apply.
* **Staleness.** Each package task carries a content checksum. Loading a package again skips unchanged tasks; when
  content has changed the old open item is retired ("stale: review package content changed") and a new version is
  created, so a reviewer never decides on content that no longer matches the corpus.

## API (administrator; clinicians where stated)

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/admin/assurance/review-queue` | counts by state and type (admin, clinician) |
| `POST /api/v1/admin/assurance/reviewer-credentials`, `…/<id>/revoke` | record and revoke verified credentials (admin) |
| `POST /api/v1/admin/assurance/review-items/<id>/assignments` | assign a credentialed reviewer (admin) |
| `POST /api/v1/admin/assurance/review-items/<id>/retire` | retire an item (admin) |

## Review package `evidence_governance`

Built by `tools/build_review_packages.py` (`--check` in CI and in a regression test), loaded with:

```bash
flask --app app preventvital enqueue-review-package --name evidence_governance --admin-email <admin> [--check-stale]
```

| Task type | Tasks | Assurance item type |
|---|---|---|
| Source documents (eligible, ranked by evidence type, Indian first) | 100 | document |
| Guideline versions (all families) | 51 | document |
| Illustration mappings | 95 | illustration |
| Terminology terms (emergency terms first) | 50 | terminology_mapping |
| Regional-language forms | 51 | terminology_mapping |
| Evidence conflicts | 6 | claim |
| **Total** | **353** | |

Loading it into a fresh synthetic database created 353 pending items (screenshots in
`docs/design/screenshots/phase18b/`).

## Phase 18A CI failure and its regression test

Phase 18A CI once failed because a committed review package was stale after the corpus changed.
`tests/assurance/test_review_workflow.py::test_review_packages_are_not_stale` now runs
`build_review_packages.py --check` in the test suite, so a stale package fails locally before CI.

## Tests

`tests/assurance/test_review_workflow.py` (7 tests): credential rules, assignment rules and state progression,
revoked credentials, retirement, revision and rejection, idempotent loading and staleness, package counts.
