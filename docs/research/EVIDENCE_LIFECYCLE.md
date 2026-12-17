# Evidence lifecycle (Phase 18, §13)

Code: `preventvital/knowledge/lifecycle.py`, `tools/evidence_lifecycle.py`, `KnowledgeService.rollback` and
`retire_sources`. Tests: `tests/knowledge/test_phase18_lifecycle.py`.

**What the lifecycle never does:**
* It never changes clinical content.
* It never decides anything clinical.
* It never uses a language model. Conflicts are **not** resolved automatically; every unresolved item goes to the
  qualified clinical review queue (assurance `ReviewItem`, two reviewers required).

```
python tools/evidence_lifecycle.py report [--retraction] [--check]   # integrity, duplicates, superseded, retraction, conflicts
python tools/evidence_lifecycle.py snapshot LABEL                     # immutable, content-addressed corpus snapshot
python tools/evidence_lifecycle.py compare LABEL                      # what changed since a snapshot
python tools/evidence_lifecycle.py retire SOURCE_ID REASON "NOTE" [--superseded-by ID]
```

Outputs: `knowledge/lifecycle/lifecycle_report.json`, `knowledge/review/lifecycle_queue.json`,
`knowledge/lifecycle/retired.json`, `knowledge/snapshots/<label>.json`.

## 1. Versioning

* **Registry versioning** (Phase 8) is unchanged. A changed document becomes a new version; the old version is
  superseded and kept, and the new version returns to `pending_review`.
* **Manifest records** carry `version`, `guideline_series` and `supersedes`. A source cannot supersede itself.

## 2. Integrity

`verify_corpus` checks every acquired file:
* manifest identity and licence
* the logged sha256 of the processed file
* the document parses as an ingestible document

**Result (2026-12-17):** 0 hard problems and 0 unparsable files. The only non-acquired records are the 2 oversized
PDFs, which are recorded as blocked.

## 3. Duplicates

| Kind | Method | Result |
|---|---|---|
| Exact | sha256 of normalised text | 1 pair: `nhlbi_sleep_apnea_causes` = `nhlbi_sleep_apnea_causes_and_risk_factors` (pre-existing). **Retired** as `duplicate` |
| Near | MinHash (64 permutations, fixed seed), 16×4 banding, then exact Jaccard ≥ 0.80 on word 5-gram shingles | 0 |
| Identifier | same DOI, PMID or PMCID on two records | 0 |

Duplicates are not counted toward coverage: retired sources are excluded from import, coverage and the index.

## 4. Superseded and retracted evidence

* **Superseded candidates** come from three signals:
  * declared `supersedes` links
  * several versions in one `guideline_series`
  * the same publisher with a near-identical title (Jaccard ≥ 0.85) and a different year

  Result: 0 candidates. The ICMR oesophageal consensus (2014) is recorded as dated, and "outdated" questions are
  part of the evaluation set.
* **Retraction monitoring** checks the PubMed publication types of every PMID: Retracted Publication, Retraction of
  Publication, Expression of Concern. The check is dated and repeatable.

  Live run 2026-12-17: **92 PMIDs checked, 0 flagged, 0 errors.** A flagged source becomes a `document` review item.
  It is not removed automatically: a reviewer retires it with reason `retracted`.

## 5. Conflicts and applicability

**Concepts checked:** BMI overweight and obesity cut-offs, waist circumference cut-off, hypertension threshold,
HbA1c and fasting glucose diagnostic thresholds.

**Method.** The checker reads sentences that mention a concept and extracts the numbers. Normalisation changes
formatting only: case, spaces, "percent" to %, "cm", trailing ".0". It never changes a number.

**Classification.**
* `geography_differs`: the groups come from disjoint geographies, which is likely an applicability difference.
* `unresolved`: anything else.

Both classes are queued with resolution `clinical_review_required`.

**Result (2026-12-17):** 5 conflict candidates, all `unresolved`, all queued. Examples:
* Hypertension 130/80 (US sources) vs 140/90 (ICMR)
* BMI 23/25 (Asian cut-offs) vs 25/30
* Waist 80/90 cm vs 35/40 inches
* HbA1c 6.5 % diagnosis vs 7 % treatment target

The last two show why this is a reviewer's job: those pairs are different concepts or different units, not
contradictions.

## 6. Review and retirement

`retired.json` reasons: superseded, retracted, withdrawn_by_publisher, licence_withdrawn, duplicate,
clinical_review_rejected.

* Every entry needs a date and a note.
* `superseded` needs `superseded_by`.
* An entry is validated **before** the file is written. This was found and fixed in Phase 18; the test asserts
  that a rejected entry never reaches the file.
* `KnowledgeService.retire_sources` tombstones the active registry documents.

## 7. Snapshots and rollback

* **Snapshots** record the sha256 of every corpus file and manifest plus the retired list, sealed by a snapshot hash.
  They are immutable: an existing label is refused.
* **`compare`** reports added, removed and changed files, and whether the snapshot itself is intact.
* **Registry rollback.** `KnowledgeService.rollback(doc_key, version)`:
  * restores a superseded version with its chunks
  * makes it active again with status `pending_review`; an earlier approval is **not** reinstated without
    re-review
  * re-indexes it
* **Corpus rollback** = revert the commit, then re-import. Snapshots identify the exact file set.

## 8. Review queue

`review_queue_items` turns the report into assurance review items:
* conflicts become `claim` items
* superseded, retraction and duplicate findings become `document` items

`enqueue` creates them with `required_reviewers = 2`. Nothing is approved here.

The queue for 2026-12-17 is in `knowledge/review/lifecycle_queue.json`: 6 items (5 conflicts, 1 duplicate).

## 9. Known limitations

* **PDF parsing.** Headings are detected from font size, weight and capitals. Multi-column flowcharts in some STWs
  can come out with adjacent boxes interleaved. Five ICMR/NHM sections were flagged as instruction-like because of
  the phrase "act as" (false positives). They are not indexed, and the screen was left unchanged.
* **Conflict detection** covers six numeric concepts only. Unit conversion is deliberately not attempted.
* **Retraction monitoring** covers PubMed-indexed records only. Guideline withdrawals are detected only when a new
  edition is acquired.
