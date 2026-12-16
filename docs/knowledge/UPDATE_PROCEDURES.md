# Knowledge update procedures (PR 8)

Nothing is published automatically. Every update produces new `pending_review` versions.

## Routine refresh

```bash
flask --app app preventvital knowledge acquire --delay 1.1        # re-fetch manifest sources (allowlist only)
flask --app app preventvital knowledge verify-sources              # files, checksums, licences, no approval keys
flask --app app preventvital knowledge import-corpus               # register + claims + incremental import
flask --app app preventvital knowledge corpus-status
flask --app app preventvital knowledge coverage --format markdown
PYTHONPATH=. python tools/build_knowledge_docs.py                  # regenerate register, licensing, coverage docs
```

* **Change detection:** the acquisition log keeps the source and corpus SHA-256; `import-corpus` skips files whose checksum is unchanged and creates version N+1 for changed files. The previous version is marked superseded and removed from the index at once, and N+1 starts at `pending_review`, so in production that document is unavailable until a clinician approves the new text. This is deliberate: an approval never carries over to text the reviewer has not seen.
* **Change summary:** `git diff knowledge/corpus` shows exactly what text changed; the review queue shows the new versions.
* **Cache invalidation:** the service drops its cached retrievers whenever a document is ingested, reviewed or deleted; the API's topic-profile cache is keyed on the corpus files and the review states, so it rebuilds when either changes. No index rebuild happens at application start.
* **Embedding model change:** `knowledge reindex` re-embeds every indexed chunk.

## Adding a source

1. Verify the licence and record it (`licensing_status`, `license`, `copyright_status`). [LEGAL]
2. Add a manifest record (no review fields). Validate with `POST /api/v1/admin/knowledge/manifests/validate` or by running the tests.
3. If the host is new, add it to `ALLOWED_HOSTS` in `acquisition.py` **and** to the deployment's network egress policy, through code review.
4. `knowledge acquire --only <source_id>`, `verify-sources`, `import-corpus`, then clinician review.

## Evaluation after updates

`PYTHONPATH=. python tools/evaluate_ncd.py --sets development` while tuning; the held-out set is frozen (`knowledge/evaluation/FROZEN.json`) and run only for release reports. Any emergency miss exits with status 2 and blocks release.
