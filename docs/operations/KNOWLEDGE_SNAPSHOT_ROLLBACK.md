# Knowledge snapshots, activation and rollback (Phase 18B, I14; drill Phase 18C)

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
| `phase18b-2026-12-18` | `5df3acbdff11931b` | valid on 2026-12-18; in today's tree one recorded manifest (acquisition log) differs, so it validates only after a git restore (see drill) | no (no approved review) |
| `phase18c-2026-12-20` | `11d744ba5f84dcd3` | valid, 0 problems, 0 now-ineligible sources | no (no approved review) |

## Rollback drill (Phase 18C, 2026-12-20)

```bash
PYTHONPATH=. python tools/snapshot_rollback_drill.py --current phase18c-2026-12-20 \
  --previous phase18b-2026-12-18 --previous-ref 620cc16
```

The report is in `docs/evaluation/phase18c_snapshot_drill.json`. It is a technical exercise: activation runs only in
temporary directories, with a synthetic approval object (`DRILL-SYNTHETIC-NOT-AN-APPROVAL`). It is not an approval
and activates nothing.

| Step | Result |
|---|---|
| Current snapshot validation | valid, 0 problems |
| Previous snapshot files restorable from git at 620cc16 | 953 of 953 hashes match |
| Activate 18C, then roll back to 18B, in the working tree | 18C activated; rollback **refused**, because the acquisition-log manifest changed after 18B |
| Activate 18C, then roll back to 18B after restoring 620cc16 files into a temporary tree, with **current** eligibility | rolled back |
| Real `activation_log.json` | unchanged (only the `created` entry from snapshot creation) |

The rollback procedure that follows from the drill:

1. Obtain an approved review reference. The activating person must not be one of its reviewers.
2. Restore the previous snapshot's corpus files and manifests from git at the commit that created it.
3. Run `snapshot validate`.
4. Call `activate(previous, rollback=True)`. Eligibility is re-checked against today's retractions and quarantines,
   so a source retracted since then still blocks the rollback until it is retired in a new snapshot.
5. Invalidate retriever caches (`cache_invalidation: required`).

## Tests

`tests/knowledge/test_phase18b_governance.py`: snapshots are immutable and validate; activation requires approval;
separation of duties; activation re-checks eligibility (a retracted source is refused) and a failed rollback keeps the
active snapshot; an altered snapshot is invalid. `tests/knowledge/test_phase18c_completion.py`: the newest snapshot
validates and the drill's activation path never touches the real activation log.

## Limitation

A snapshot records the knowledge state; restoring corpus *files* from an older snapshot uses git history (the
snapshot's hashes say exactly which files). There is no one-command file restore, by design, so that a restore always
goes through review.
