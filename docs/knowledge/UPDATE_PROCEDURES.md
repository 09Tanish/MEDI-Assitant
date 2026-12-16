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
5. PR 8B hosts and egress: the deployment must allow `www.nhlbi.nih.gov` and `www.niddk.nih.gov` (in addition to
   the PR 8 hosts) only on the machine that runs `knowledge acquire`; the serving application needs no egress for
   the knowledge corpus. A source whose page cannot be extracted or whose host is unreachable is recorded as
   `method: "blocked"` with a reason (never silently dropped).
6. Regenerate derived artefacts: `tools/build_knowledge_docs.py`, `tools/build_gap_backlog.py` (and
   `--snapshot after` for a new comparison point), `tools/build_review_packages.py`. CI runs each with `--check`.

## Optional local LLM in deployment (PR 8B)

`PREVENTVITAL_LLM_PROVIDER=local` loads a Hugging Face model in-process. It needs the optional `torch` and
`transformers` packages and the model weights pre-downloaded into the image's HF cache. The server must not
download models at request time; set `HF_HUB_OFFLINE=1`. Measured CPU latency with Qwen2.5-1.5B is about 20 s or
more per answer (see `docs/evaluation/GENERATED_LLM_EVALUATION.md`), which is too slow for interactive use on a
small instance. `none` (extractive) remains the default and the recommended production setting until a reviewed
model and hardware are chosen [CLINICAL].

## Evaluation after updates

`PYTHONPATH=. python tools/evaluate_ncd.py --sets development` while tuning; the held-out set is frozen (`knowledge/evaluation/FROZEN.json`) and run only for release reports. PR 8B sets:
`tools/evaluate_phase8b.py` (development for tuning; `heldout`, `safety`, `multilingual` frozen in
`knowledge/evaluation/phase8b/FROZEN.json`; `fresh` frozen separately in `FROZEN_FRESH.json`). Any emergency miss blocks release: `evaluate_ncd.py` exits with status 2, `evaluate_phase8b.py --fail-on-emergency-miss` with status 1.
