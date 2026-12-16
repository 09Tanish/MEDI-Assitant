# Knowledge review workflow (PR 8)

**Roles.** Administrators import, submit and reindex. Clinicians record review decisions. Anonymous users can read public topic pages and ask questions; they cannot reach any admin or index-changing endpoint. Clinician and administrator roles cannot be obtained through public registration (PR 1).

## Lifecycle of a document

```
manifest record ──acquire──▶ corpus file (checksummed) ──import──▶ registry version N: pending_review
                                                                        │ indexed in unreviewed_dev only
                         clinician reviews exact version N ─────────────┤
                                                   approved ──▶ indexed in `approved` (production-visible)
                                                   rejected ──▶ not indexed
publisher update ──re-acquire──▶ new checksum ──import──▶ version N superseded; N+1: pending_review (approval never carries over)
withdrawn / replaced ──▶ admin deletes or retires the document (tombstoned, removed from both indexes)
```

* Production (`PREVENTVITAL_ENV=production`) never answers from `pending_review`, `rejected` or superseded versions: the configuration refuses `KNOWLEDGE_ALLOW_UNREVIEWED` in production and the query path checks the collection again.
* A decision must name the version reviewed; a stale version is refused with 409.

## Claim-level review

`knowledge_claims` holds statements that PreventVital shows as its own text rather than as a quoted source:
* `emergency_action` — the eight cardiac arrest pathway steps;
* `original_summary` — sentences of the WHO fact-sheet summaries written for this project.

A clinician approves or rejects one claim against its `statement_sha` (`POST /api/v1/admin/knowledge/claims/<key>/review`). If the wording changes, `sync_claims` resets the claim to `pending_review`. Administrators get 403.

## Admin dashboard

`/knowledge/admin` (static shell; data from role-checked endpoints): status and index readiness, source register, coverage, review queue (pending documents, pathway claims), ingestion errors, duplicate chunks, blocked sources and gaps, committed evaluation results, and URL candidate submission. Every write is audited (`knowledge.corpus.import`, `knowledge.claim.review`, `knowledge.source_candidate`, `knowledge.manifest.validate`, plus the PR 3 document actions).

## Limitations

* No named reviewers exist yet; nothing is approved. [CLINICAL]
* Whether the clinician role is sufficient qualification for each topic is an organisational decision. [LEGAL] [SPEC]
