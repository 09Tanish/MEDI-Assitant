# Phase 21B OCR evaluation — locked v2 hold-out

**Synthetic data only.** The project's own generator rendered every document; ground truth comes from the
generator, and the same engineer wrote generator and extractor. These figures say nothing about performance on
real laboratory reports, which were not available (§6). The specification targets (98% complete recall, 90%
whole-report exact, zero unflagged material numeric errors) are targets, not proof.

## 1. Protocol

* Hold-out: `evaluation/ocr/manifest_v2_holdout.json` — 66 new base reports (seed 212042) and 6 unseen
  non-laboratory documents, 282 documents, 1,656 ground-truth observations; three layout families never seen in
  development (alternative headings, unit column before the result, specimen column).
* Frozen by hash (`evaluation/ocr/FROZEN_v2.json`) at commit `d6eff02`, before any Phase 21B extraction change.
  Configurations declared in `evaluation/ocr/FINAL_RUN_PLAN_v2.json` (commit `d6b6a29`) before any run.
* Each configuration run **once** (`tools/evaluate_phase21.py --manifest v2 --final-run --split holdout`),
  starting from commit `d6b6a29`. The default run used exactly that code. One further change, committed in `ac2b22b`
  at about the time the PaddleOCR run started, may have been loaded by the PaddleOCR and legacy runs: an
  incomplete PaddleOCR model directory now fails as `ocr_unavailable`. It is an error path only and cannot change output when the models are
  present, as they were.
* **Environment deviation (found after the runs).** All three hold-out runs, and the full v1 dev/validation
  selection runs, had the isolated PaddleOCR package directory on `PYTHONPATH`, so they loaded OpenCV 4.10 and
  NumPy 2.3.5 from it instead of the application's OpenCV 5.1 and NumPy 2.5.5. This is the environment PaddleOCR
  would run in, but not the default deployment. Re-running the v1 splits with the application environment after
  the hold-out (Tesseract default): dev recall 0.851 vs 0.848 and whole-report 0.582 vs 0.587; validation 0.814 vs
  0.821 and 0.490 vs 0.529. Differences are scattered ±1 observation per document in both directions; zero wrong
  observations without a mandatory check in both environments (0/290 dev, 0/208 validation). The v2 hold-out was
  **not** re-run; read the default figures with this uncertainty of a few points.
* All development and selection used the v1 dev split; v1 validation confirmed it
  (`docs/research/OCR_TECHNOLOGY_COMPARISON.md` §5). Machine: 4 vCPU, 15 GB RAM, no GPU, one run at a time.
* Scoring definitions as in Phase 21 (`docs/evaluation/PHASE21_OCR_BENCHMARK.md`): a complete observation has
  name, value, unit and reference interval all correct; "no highlight" = `needs_review` false; "no mandatory
  check" = no `required_fields`. Spurious rows count as wrong.

## 2. Results (282 documents, run once)

| Metric | Tesseract default | PaddleOCR (optional) | Legacy pre-Phase-21 |
|---|---|---|---|
| Complete-observation recall | 0.799 (1324/1656) | 0.905 (1498/1656) | 0.614 (1016/1656) |
| Complete-observation precision | 0.849 (1324/1560) | 0.938 (1498/1597) | 0.652 (1016/1558) |
| Numeric exact (matched) | 0.959 (1372/1431) | 0.997 (1463/1467) | 0.959 (1241/1294) |
| Unit accuracy | 0.929 (1409/1517) | 0.967 (1521/1573) | 0.904 (1173/1297) |
| Reference interval accuracy | 0.962 (1459/1517) | 0.987 (1553/1573) | 0.854 (1108/1297) |
| Method extraction accuracy | 0.908 (414/456) | 0.973 (459/472) | 0.000 (0/451) |
| Whole-report exact | 0.514 (142/276) | 0.710 (196/276) | 0.254 (70/276) |
| Processing success | 0.953 (263/276) | 0.957 (264/276) | 0.964 (266/276) |
| Document class accuracy | 0.996 (275/276) | 1.000 (276/276) | — |
| Non-lab documents refused | 1.000 (6/6) | 1.000 (6/6) | 0.167 (1/6) |
| Spurious observations | 43 | 24 | 261 |
| Wrong among observations with **no highlight** | 0.000 (0/240) | 0.000 (0/227) | 0.111 (98/884) |
| Wrong among observations with **no mandatory check** | 0.034 (12/351) | 0.035 (12/338) | {'correct': 0, 'n': 0, 'rate': None, 'ci95': None} |
| Manual review burden (highlighted share) | 0.846 (1320/1560) | 0.858 (1370/1597) | 0.433 (674/1558) |
| Wrong among highlighted (correction burden) | 0.179 (236/1320) | 0.076 (104/1370) | 0.659 (444/674) |
| CER | 0.2444 | 0.2285 | 0.2881 |
| Peak RSS MB | 629.7 | 2058.0 | 758.9 |

Against the specification targets: complete recall 0.799 (default) / 0.905 (PaddleOCR) vs 0.98 — **not met**;
whole-report exact 0.514 / 0.710 vs 0.90 — **not met**; wrong observations with no highlight 0 / 0 — met on this
synthetic set; wrong observations with no mandatory check 12 / 12 — **not met** (§5).

## 3. By document type (complete recall / whole-report exact)

| Document type | Tesseract default recall / whole | PaddleOCR (optional) recall / whole | Legacy pre-Phase-21 recall / whole |
|---|---|---|---|
| native_pdf | 0.99 / 0.91 | 0.99 / 0.91 | 0.80 / 0.53 |
| photo_heic | 0.91 / 0.57 | 0.91 / 0.57 | 0.60 / 0.14 |
| photo_jpeg:blur | 0.00 / 0.00 | 0.00 / 0.00 | 0.02 / 0.00 |
| photo_jpeg:clean | 0.92 / 0.58 | 0.95 / 0.75 | 0.67 / 0.25 |
| photo_jpeg:cropped | 0.82 / 0.33 | 0.97 / 0.83 | 0.58 / 0.25 |
| photo_jpeg:glare | 0.68 / 0.42 | 0.86 / 0.50 | 0.65 / 0.25 |
| photo_jpeg:low_light | 0.72 / 0.23 | 0.85 / 0.38 | 0.65 / 0.08 |
| photo_jpeg:low_resolution | 0.25 / 0.00 | 0.91 / 0.58 | 0.45 / 0.17 |
| photo_jpeg:perspective | 0.70 / 0.33 | 0.81 / 0.50 | 0.41 / 0.08 |
| photo_jpeg:perspective_shadow | 0.43 / 0.08 | 0.93 / 0.75 | 0.69 / 0.17 |
| photo_jpeg:rotated_90 | 0.92 / 0.58 | 0.99 / 0.92 | 0.00 / 0.00 |
| photo_jpeg:shadow | 0.64 / 0.08 | 0.93 / 0.69 | 0.69 / 0.15 |
| scanned_pdf | 0.88 / 0.58 | 0.93 / 0.71 | 0.62 / 0.21 |
| screenshot_png | 0.88 / 0.53 | 0.96 / 0.87 | 0.72 / 0.20 |


Blurred photographs are refused by the quality gate in the current pipeline (recall 0 by design). Six of six
unseen non-laboratory documents were refused in every configuration.

## 4. Latency (seconds per document)

|---|---|---|---|
| appointment_slip_png | 0.463 / 0.463 | 2.134 / 2.134 | 0.403 / 0.403 |
| discharge_note_pdf | 0.003 / 0.003 | 0.005 / 0.005 | 0.209 / 0.209 |
| ecg_report_pdf | 0.003 / 0.003 | 0.003 / 0.003 | 0.215 / 0.215 |
| native_pdf | 0.008 / 0.03 | 0.009 / 0.018 | 0.358 / 0.887 |
| pharmacy_bill_pdf | 0.006 / 0.006 | 0.007 / 0.007 | 0.214 / 0.214 |
| photo_heic | 2.442 / 3.165 | 7.541 / 9.587 | 2.199 / 2.335 |
| photo_jpeg | 1.918 / 3.255 | 6.626 / 9.94 | 1.77 / 2.396 |
| radiology_report_pdf | 0.003 / 0.003 | 0.004 / 0.004 | 0.21 / 0.21 |
| scanned_pdf | 2.302 / 5.042 | 7.171 / 21.433 | 6.044 / 12.531 |
| screenshot_png | 1.523 / 2.294 | 6.454 / 10.392 | 0.78 / 1.038 |
| vaccination_certificate_pdf | 0.002 / 0.002 | 0.003 / 0.003 | 0.218 / 0.218 |

Peak resident memory: default ≈ 0.63 GB, PaddleOCR ≈ 2.06 GB, legacy ≈ 0.76 GB (process RSS over the
whole run, see the JSON). Queued uploads return in ≈ 10 ms median / 13 ms p95 without reading the document
(`tests/labs/test_phase21b_jobs.py::test_queued_upload_never_runs_ocr_in_the_request`).

## 5. Findings

1. **No wrong observation was shown without a highlight** in either Phase 21B configuration (0/240, 0/227).
2. **12 wrong observations had no mandatory check** in both configurations — engine-independent, all on text
   PDFs, all highlighted with a soft warning:
   * 11 rows from a duplicated page in a multi-page package (H040). The duplicate page was detected, but its rows
     were only highlighted. **Fixed after the hold-out** (rows on a duplicate page are now mandatory checks;
     `tests/labs/test_phase21b_ocr.py::test_rows_on_a_duplicated_page_are_mandatory_checks`). Not re-measured on
     the hold-out.
   * 1 TSH interval printed as trimester strata (H014) mis-assembled; flagged `invalid_reference_range` (soft on
     text pages). Not changed; recorded for the final audit.
3. Every OCR observation (scans, screenshots, photographs) that was wrong had a mandatory check in both
   configurations.
4. Generalisation gap: the default dropped from 0.848 (v1 dev) / 0.821 (v1 validation) to 0.799 on unseen
   layouts; PaddleOCR from 0.929 / 0.932 to 0.905. Text PDFs: 0.99 recall, 0.91 whole-report (the misses are the
   duplicate page and stratified intervals above).
5. Manual correction burden: among highlighted observations, 17.9% needed a correction with the default and 7.6%
   with PaddleOCR; the share of highlighted observations is about 85% in both (PaddleOCR's uncalibrated scores
   make every OCR numeric field mandatory).
6. Low-resolution and shadowed photographs remain the weakest conditions for Tesseract (0.25 and 0.43–0.64
   recall). Photographs stay refused in production regardless (W21).

## 6. Representative reports

No consented, de-identified or licensed source of real laboratory reports was available. Nothing was scraped or
downloaded; synthetic and real data remain separate by construction (there is no real data). Independent
annotation was not possible without real documents. W21 and W23 remain open; the acceptance protocol for real
photographs is `docs/design/MOBILE_REPORT_SCANNING.md`.

## 7. Raw results

`docs/evaluation/phase21b_ocr_results.json` (overall, by type, latency and configuration for the v2 runs, the v1
dev/validation selection runs and the engine screening; no per-observation dumps).
