# Phase 21B — OCR completion package

Authorised by the repository owner on 2026-12-22 (Phase 20B conditionally accepted). Stacked on PR #21
(`8ef9dba`). Phase 18 and Phase 20 weaknesses are preserved unchanged for the final system-wide audit.
Nothing here is clinically approved; all accuracy evidence is synthetic.

## 1. Baseline verified

Phase 21 at `8ef9dba` reproduced: Tesseract PSM 4 with Otsu profiles, dev subset recall 0.740 and whole-report
0.500 (identical to the Phase 21 record); synchronous extraction (`LAB_PROCESS_INLINE`); photos refused in
production; no real-report evaluation. The three review levels are kept distinct throughout:

| Level | Meaning |
|---|---|
| mandatory check (`required_fields`) | the user must correct or explicitly verify the field before confirming |
| soft warning (`uncertain_fields`) | highlighted; no extra action required |
| no highlight | shown plainly; still part of the report the user confirms |

## 2. What was built

### 2.1 Bounded asynchronous extraction (W22, REQ-132)

```
upload ──► store encrypted original ──► job(queued) ──► 202 {processing}
                                            │
            lab-worker (N processes) ◄──────┘  claim: SELECT … FOR UPDATE SKIP LOCKED, lease = deadline + 60 s
                 │ extract outside any transaction (private 0700 temp dir, cancellation probe every second)
                 ▼
            re-lock job + report ──► discard if: deleted · cancelled · lease lost · status changed · consent gone
                 │
                 └──► service.apply_extraction (the single result writer, shared with inline mode)
```

* `preventvital/labs/jobs.py`, migration `0017` (job attempt, worker, lease, cancel request; upload idempotency
  HMAC), `POST …/cancel`, `POST …/retry`, `/status.processing`, CLI `lab-worker`, `entrypoint.sh worker`.
* Production queues by default; inline mode is unchanged for development and tests.
* Idempotency key (`Idempotency-Key`, 16–128 URL-safe characters) is stored only as a per-user HMAC.
* Retries only for transient codes (`ocr_timeout`, `processing_timeout`, `extraction_error`, `worker_lost`,
  `cancelled`) and at most `LAB_MAX_ATTEMPTS`; deterministic refusals are never retried.
* Bounds: 3 active jobs per user (429), 200 overall (503), optional `RLIMIT_AS` per worker.
* Job rows and audit events carry codes and timings only — no names, values or text.

### 2.2 OCR engines (OCR-04, REQ-133)

Previously blocked engines were re-attempted through permitted hosts only (no bypass). PaddleOCR PP-OCRv5 was
clearly best on synthetic dev and validation splits and became an **optional** engine
(`LAB_OCR_ENGINE=paddleocr`), loaded only from a local model directory. Tesseract stays the default. docTR and
Docling are evaluation only; Surya is excluded on its non-commercial weight licence. Details and numbers:
`docs/research/OCR_TECHNOLOGY_COMPARISON.md` §5.

### 2.3 Engine-aware confidence (OCR-12, REQ-134)

Abstention thresholds are engine-specific. For an engine they were not calibrated on, every OCR value, unit and
interval is a mandatory check (`labs-confidence-1.1.0`). This makes PaddleOCR safe to offer but does not reduce
verification burden; burden reduction needs real-report calibration (W26).

### 2.4 Numbers and units

UCUM spellings `10*3/µL`, `10*6/µL` resolve to their canonical units. Superscript losses such as `1043/uL` or
`103/uL` are deliberately **not** mapped: a lost exponent changes the magnitude, so they stay unrecognised and
mandatory. Colon decimals (`5:2`) and other confusables remain flagged, never corrected.

### 2.5 Fresh locked hold-out (OCR-17, REQ-135)

`tools/ocr_benchmark_v2.py`: 66 new base reports (seed 212042), three unseen layout families (alternative
headings, unit column before result, specimen column) and six unseen non-laboratory documents (pharmacy bill,
radiology, ECG, discharge note, vaccination certificate, appointment slip) — 282 documents. Frozen by hash before
any 21B extraction change; configurations declared in `evaluation/ocr/FINAL_RUN_PLAN_v2.json` before running;
each run once. Results: `docs/evaluation/PHASE21B_OCR_EVALUATION.md`.

## 3. OCR-01..OCR-20 status after Phase 21B

| OCR | REQ | Status | Phase 21B change / what remains |
|---|---|---|---|
| 01 Classification | 097 | verified (synthetic) | 6/6 unseen non-lab documents refused on the v2 hold-out |
| 02 Photo quality | 098 | restricted pending real data | Photos still refused in production (W21). PaddleOCR improves simulated photos only |
| 03 Preprocessing | 099 | verified | Greyscale profiles required for PaddleOCR (binarisation hurt it) |
| 04 Engine comparison | 100 | verified (synthetic) | PaddleOCR, docTR, Docling evaluated; Surya excluded (licence). PaddleOCR optional |
| 05 Tables | 101 | verified (synthetic) | Three unseen layouts in v2; Docling table model not better here |
| 06 Multi-page / mixed patient / duplicates | 102 | verified, **post-hold-out defect** | Duplicate-page rows on text PDFs had only a soft warning (§4) |
| 07 Indian layouts | 103 | synthetic only | No consented, de-identified or licensed real reports available (W23) |
| 08 Identity classes | 104 | verified | — |
| 09 Numbers | 105 | verified (synthetic) | Multiplier spellings; garbled exponents kept unrecognised |
| 10 Units / intervals | 106 | verified, **post-hold-out finding** | A trimester-stratified TSH interval on a text PDF misparsed with a soft warning (§4) |
| 11 Method/specimen | 107 | verified | Specimen-column layout in v2 |
| 12 Confidence | 108 | synthetic only | Engine-aware thresholds; calibration on real data outstanding (W26) |
| 13 Provenance | 109 | verified | Originals and coordinates unchanged |
| 14 Verification UI | 110 | verified | Processing controls (stop, try again, attempt x of y) |
| 15 DQ integration | 111 | verified | Unchanged |
| 16 LOINC method linkage | 112 | prepared, pending review | Unchanged (W13 not reopened) |
| 17 Benchmark | 113 | synthetic, not independent | Fresh v2 hold-out run once; same author as extractor |
| 18 Document security | 114 | verified | Job limits, private temp dirs, local models only, no content in job rows |
| 19 Performance | 115 | verified, load test outstanding | Async worker; queued upload p95 ≈ 13 ms (tests); release load test (W22, Phase 25) |
| 20 Regression | 116 | verified | Full suite with PostgreSQL at the 21B gate |

## 4. Post-hold-out findings (recorded, not re-measured)

* **Duplicate pages on text PDFs.** In a multi-page package with a duplicated page (H040), page 3 was correctly
  detected as a duplicate of page 2, but its 11 repeated rows carried only soft warnings (`duplicate_candidate`,
  `conflicting_values`) on text pages. Fix applied after all three hold-out runs: every row on a page detected as a
  duplicate is now a mandatory row check — the user keeps or excludes it before confirming
  (`tests/labs/test_phase21b_ocr.py::test_rows_on_a_duplicated_page_are_mandatory_checks`). Re-analysing H040 after
  the fix: all 11 extra rows carry a mandatory check, the 24 genuine rows are unchanged. Repeats *within* a page keep
  their Phase 20 handling (highlighted; de-duplicated or excluded from engines by the data-quality layer); a broader
  rule was tried and withdrawn because it changed established Phase 20 confirmation behaviour. The hold-out is not
  re-run to claim a fixed figure.
* **Stratified intervals.** A TSH interval printed as trimester strata on a text PDF was mis-assembled; it carried
  `invalid_reference_range` (soft on text pages, mandatory on OCR pages). Not changed in 21B: text-layer review
  rules are established Phase 20/21 behaviour; recorded for the final audit.

## 5. Representative reports

No consented, de-identified or licensed source of real laboratory reports was available to this project. None was
scraped or downloaded. Real-data evaluation (W21, W23) and independent annotation remain blockers; the acceptance
protocol is in `docs/design/MOBILE_REPORT_SCANNING.md`.

## 6. Security

* No document, page, crop or text left the machine during development or evaluation; all engines ran locally,
  models were read from local caches with network downloads disabled at run time.
* PaddleOCR cannot download: it requires `LAB_PADDLE_MODEL_DIR`, refuses an incomplete directory
  (`ocr_unavailable`), and disables the model-source connectivity probe.
* Worker temporary files live in a private per-job directory and are removed; job rows, audit and logs carry no
  report content (`tests/labs/test_phase21b_jobs.py`).
* Cancellation, deletion, consent withdrawal and account erasure during extraction discard the result
  (SQLite and PostgreSQL tests). Bandit `-lll` clean at the gate.
* Not claimed: production-grade security or DPDP compliance.

## 7. Remaining blockers

W21 (real photographs), W22 load test, W23 (real reports, independent annotation), W26 (PaddleOCR licence,
calibration, packaging), HAZ-064/065 committee review, all Phase 18 and Phase 20 items as recorded.
