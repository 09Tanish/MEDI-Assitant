# Knowledge snapshots, activation and rollback (Phase 18B, I14)

Status: **implemented and technically verified.** One snapshot exists; **no snapshot has been activated**, because
activation needs an approved clinical review and none exists.

## What a snapshot holds

`preventvital/knowledge/snapshots.py` writes `knowledge/snapshots/<label>.json`, immutable and self-hashed. It extends
the Phase 18 content-addressed snapshot with:

* corpus files and hashes, manifests and retirements;
* source register versions (source → doc key, publication date, guideline version);
* chunk provenance (ordered chunk-text hashes per file, from which chunk ids derive) and the integrity-manifest hash;
* chunking parameters, embedding backend and model, index collections;
* terminology file hashes;
* eligibility control-file hashes and the list of sources excluded at creation;
* approval references recorded in the guideline registry;
* the newest evaluation results file and its hash;
* creation date.

`knowledge/snapshots/activation_log.json` is the append-only audit history: created, activated, rolled back,
activation refused, activation failed.

## Operations

```bash
PYTHONPATH=. python tools/evidence_intelligence.py snapshot create <label>
PYTHONPATH=. python tools/evidence_intelligence.py snapshot validate <label>
```

Activation and rollback are code paths (`snapshots.activate(label, actor=, approval=, rollback=)`) that require:

1. an approval object naming an **approved review reference**; otherwise the attempt is logged as
   `activation_refused`;
2. separation of duties: the person activating cannot be one of the approving reviewers;
3. re-validation: self-hash, every file present with its recorded hash, integrity manifest;
4. **a re-check of current eligibility**: a snapshot containing a source that is *now* retracted, quarantined,
   retired, withdrawn or otherwise prohibited is refused. This applies to rollback too: rolling back can never
   reactivate retracted, revoked, expired or prohibited evidence.

If activation fails, the previously active snapshot stays in force and the failure is logged with the reason. A
successful activation records `cache_invalidation: required`; retriever caches are also keyed on the eligibility
signature, so eligibility changes invalidate them independently.

## Current state

| Snapshot | SHA-256 (prefix) | Validation | Active |
|---|---|---|---|
| `phase18b-2026-12-18` | `5df3acbdff11931b` | valid, 0 problems, 0 now-ineligible sources | no (no approved review) |

## Tests

`tests/knowledge/test_phase18b_governance.py`: snapshots are immutable and validate; activation requires approval;
separation of duties; activation re-checks eligibility (a retracted source is refused) and a failed rollback keeps the
active snapshot; an altered snapshot is invalid.

## Limitation

A snapshot records the knowledge state; restoring corpus *files* from an older snapshot uses git history (the
snapshot's hashes say exactly which files). There is no one-command file restore, by design, so that a restore always
goes through review.
