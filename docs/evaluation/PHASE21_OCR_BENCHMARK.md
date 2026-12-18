# Phase 21 OCR benchmark (OCR-17, OCR-19)

**Everything here is measured on generated, synthetic reports.** Ground truth comes from the generator, not from
independent annotation, and the layouts are not representative of real Indian laboratory reports (W23). These are
engineering measurements, not clinical validation. The 98% complete-observation figure in the roadmap is a research
target; it is **not** met and is not claimed.

Machine-readable results: `docs/evaluation/phase21_ocr_results.json` (built by `tools/build_phase21_results.py`
from `tools/evaluate_phase21.py` outputs; no figure is typed by hand). Performance:
`docs/evaluation/phase21_performance.json` (`tools/perf_phase21.py`). Intervals are 95% Wilson intervals.

## 1. Dataset and protocol

* `evaluation/ocr/manifest_v1.json`, frozen (`evaluation/ocr/FROZEN.json`) **before** any Phase 21 extraction code
  was written; `tools/evaluate_phase21.py` refuses to run if the manifest or generator hash differs.
* 120 base laboratory reports in 8 layout families (ruled 4-column, unruled 5-column with method, flag column,
  method line, wrapped narrow, colon list, multi-page package, urine/qualitative) plus 4 non-laboratory negatives
  (invoice, prescription, blank page, radiograph-like image), rendered as 486 documents: native PDF, scanned PDF,
  phone-photo simulations (clean, perspective, shadow, glare, low light, low resolution, blur, crop, rotation),
  HEIC and screenshots.
* Splits by base report: dev 45 (185 documents), validation 27 (105), holdout 48 (196), negatives 1/1/2.
* Tuning: dev for development and thresholds; validation to check; holdout **run once** at the end.
* Deviations, recorded honestly:
  1. Validation was used to diagnose two mandatory-check rules (`docs/data/EXTRACTION_CONFIDENCE.md` §3), so it is
     not independent for those rules.
  2. The evaluator's "baseline" silently ran the new extractor once docintel became the default; the bug was
     found (validation baseline ≈ v2) and fixed (`LAB_EXTRACTOR=legacy` forced). All baseline figures below are from
     the fixed evaluator.
  3. One defect found on holdout was fixed **after** the holdout run (§5). Holdout figures are as measured before
     that fix and were not re-run.

"Complete observation" = test identity, value, unit and reference interval all correct on the right page.
"Shown without a mandatory check" = no field the user must correct or explicitly verify; the user still confirms
the whole report.

## 2. Holdout results (run once)

| Metric | Baseline (pre-Phase-21 extractor) | Phase 21 docintel |
|---|---|---|
| Complete observations found (recall) | 0.595 (808/1357; 0.569–0.621) | **0.789** (1071/1357; 0.767–0.810) |
| Complete observation precision | 0.665 (808/1215; 0.638–0.691) | **0.818** (1071/1309; 0.796–0.838) |
| Numeric value exact | 0.949 (1019/1074) | 0.944 (1068/1132) |
| Unit as interpreted | 0.916 (985/1075) | 0.904 (1143/1264) |
| Reference interval exact | 0.801 (861/1075) | **0.956** (1208/1264) |
| Whole report exact | 0.232 (45/194) | **0.505** (98/194) |
| Wrong among not highlighted at all | 0.082 (51/626; 0.063–0.106) | **0.000** (0/254; 0–0.015) |
| Wrong among shown without a mandatory check | – (no such concept) | 0.028 (11/400; 0.015–0.049) — see below |
| Spurious rows | 140 | 45 |
| Printed method recorded correctly | 0 (not extracted) | 0.913 (513/562) |
| Methods invented when not printed | 0 | 0 |
| Unsupported tests forced onto the catalogue | 0/722 | 0/962 |
| Document class correct | – | 0.995 (193/194) |
| Non-laboratory documents refused | 0/2 | **0/2** — see §5 |
| Processing succeeded (blurred photos refused) | 0.954 | 0.959 |

**The 11 wrong rows without a mandatory check** are all on two native multi-page reports of the "duplicate page"
variant: the same page printed twice. The repeated rows are exact copies of correct values; the evaluator counts
them as spurious because the ground truth lists each result once. They carry the soft `duplicate_candidate`
highlight, and the Phase 20 duplicate rules count them once and ask the patient. On OCR pages, 0 of 24 observations
shown without a mandatory check were wrong.

Numeric and unit accuracy are on matched rows only; docintel matches many more rows (1132 vs 1074 numeric), including
harder photo rows the baseline missed entirely, so these two figures are not a like-for-like comparison.

### By document type (holdout, docintel)

| Group | Docs | Complete recall | Numeric | Unit | Interval | Whole report |
|---|---|---|---|---|---|---|
| Native PDF | 48 | 1.000 | 1.000 | 1.000 | 1.000 | 0.958 |
| Scanned PDF | 48 | 0.888 | 0.968 | 0.939 | 0.976 | 0.521 |
| Screenshot PNG | 9 | 0.860 | 0.980 | 0.912 | 0.965 | 0.444 |
| HEIC photo | 3 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Photo: clean | 6 | 0.833 | 0.969 | 0.889 | 0.972 | 0.500 |
| Photo: perspective | 6 | 0.806 | 0.969 | 0.969 | 0.938 | 0.500 |
| Photo: cropped | 10 | 0.774 | 0.894 | 0.869 | 0.984 | 0.300 |
| Photo: rotated 90° | 10 | 0.758 | 0.938 | 0.823 | 0.968 | 0.400 |
| Photo: low light | 7 | 0.702 | 0.905 | 0.826 | 0.913 | 0.286 |
| Photo: glare | 8 | 0.667 | 0.818 | 0.792 | 0.979 | 0.375 |
| Photo: shadow | 8 | 0.608 | 0.826 | 0.760 | 0.920 | 0.125 |
| Photo: perspective + shadow | 12 | 0.443 | 0.880 | 0.778 | 0.741 | 0.083 |
| Photo: low resolution | 12 | 0.186 | 0.652 | 0.460 | 0.680 | 0.000 |
| Photo: blur | 7 | refused | – | – | – | – |

Photos are the weakest class and remain refused in production (`docs/design/MOBILE_REPORT_SCANNING.md`).

## 3. Dev and validation (for reference)

| Split | Pipeline | Complete recall | Precision | Wrong among not highlighted | Wrong among no mandatory check |
|---|---|---|---|---|---|
| Dev | baseline | 0.681 (839/1233) | 0.726 | 0.032 (21/667) | – |
| Dev | docintel | 0.845 (1042/1233) | 0.883 | 0.000 (0/201) | 0.000 (0/290) |
| Validation | baseline | 0.612 (444/726) | 0.696 | 0.055 (19/345) | – |
| Validation | docintel | 0.811 (589/726) | 0.854 | 0.000 (0/127) | 0.000 (0/208)* |

\* after the two rules diagnosed on validation; before them 0.009 (2/224).

## 4. Abstention and review burden

Holdout docintel: 254 observations not highlighted (0 wrong), 1055 highlighted (241 wrong, 22.8%). 909 carried at
least one mandatory check. On OCR pages nearly every observation is a mandatory check (holdout: 899 of 923); the
OCR path guides verification but does not reduce it. CER of the OCR text against generator text 0.227, WER 0.284.

## 5. Post-holdout fix: non-laboratory documents

On holdout the synthetic invoice produced 3 "results" (e.g. "Consultation 1") and the prescription 2 (e.g.
"Tab Example 500", a dose) instead of being refused; dev and validation each had one negative (blank/radiograph-like),
which was refused. Cause: the line-pattern fallback lacked the legacy rule that an unmapped test name needs a unit or
interval. Fix (`docintel/pipeline.py`): an unmapped line-pattern row needs a recognised unit or a structurally valid
interval. Verified by `tests/labs/test_docintel.py::test_invoice_and_prescription_lines_are_not_results` (synthetic
documents built in the test) and a dev/validation re-score after the fix:

| Split | Complete recall before → after | Precision before → after | Spurious rows | Wrong without mandatory check |
|---|---|---|---|---|
| dev (185 docs) | 0.845 → 0.845 | 0.883 → 0.891 | 10 → 5 | 0/290 → 0/290 |
| validation (105 docs) | 0.811 → 0.811 | 0.854 → 0.860 | 29 → 28 | 0/208 → 0/208 |

False acceptance stayed 0 on both splits. The §3 table and `phase21_ocr_results.json` keep the pre-fix figures so
that all three splits describe the same code. The holdout set was **not** re-run, so no post-fix holdout figure is
claimed. These rows would still have needed the user's confirmation (unmapped, no unit), but offering a medicine
dose as a laboratory value is a hazard (HAZ-062) and is listed in the safety case.

### 5a. Post-holdout fix: warnings stored at upload (found during UI review)

While taking the review-screen screenshots, every row of a synthetic scan showed the same warnings ("not in the
catalogue", "No unit was found") although its test was mapped and its unit read. Cause: `labs/service.py::
refresh_report` keyed results by observation id, and Phase 21 calls it during processing, before the new rows have
ids, so every row received the last row's warnings. Effect: the review screen could show wrong warnings, and miss a
row's own blocking warning, until the next edit. Confirmation was not affected: `confirm_report` re-derives warnings
after the rows have ids and refuses on any blocking warning. Benchmark figures are not affected either: the
evaluator scores the pipeline's own evidence, not the stored warnings. Fix: results are paired with rows by
position. Regression tests: `tests/labs/test_phase21_api.py::test_stored_warnings_match_a_later_refresh_row_by_row`
and `::test_rows_with_different_findings_keep_their_own_warnings`. Both fail without the fix.

### 5b. Post-holdout fix: power-of-ten multiplier in the result cell (found by the full regression suite)

The full test suite run before committing failed the Phase 9B challenge case `sci_notation`: a result cell printed
"7.2 x10^3" with unit "/uL" was stored as 7.2 /uL, dropping the multiplier (a 1000-fold error). The legacy parser
already kept it; the docintel table path did not. Fix (`docintel/values.py::parse_result_cell`,
`docintel/pipeline.py`): the multiplier is kept in front of the unit ("x10^3/uL"). The resulting unit is not a
catalogue unit, so the value is never converted or scored and stays subject to review. Tests:
`tests/assurance/test_lab_challenge.py` (both cases pass again) and
`tests/labs/test_docintel.py::test_power_of_ten_multiplier_is_never_dropped`. The OCR benchmark prints such units
only in the unit column ("10^3/uL"), never as a multiplier after the value, so its figures are unaffected.

## 6. Engine cross-check (dev subset, 36 documents)

Tesseract PSM 4 + RapidOCR (PP-OCRv3) compared on value cells: 7 disagreements, 5 of them genuinely wrong values,
but all 9 wrong values on the subset already carried a mandatory value check. No added safety was measured, at
≈ 1.98 GB peak memory (vs ≈ 0.3–0.5 GB) and about twice the latency. Kept optional and off by default
(`LAB_OCR_CROSSCHECK`). Single-engine comparison: `docs/research/OCR_TECHNOLOGY_COMPARISON.md`.

## 7. Performance (OCR-19)

4 vCPU Linux container, Python 3.13, Tesseract 5.3.4, idle machine, 12 dev documents per class (9 screenshots),
one fresh worker per class.

| Class | Median | p95 | Max | CPU median | Peak RSS |
|---|---|---|---|---|---|
| Native PDF | 0.008 s | 0.013 s | 0.018 s | 0.008 s | 122 MB |
| Scanned PDF (1 page) | 1.99 s | 2.17 s | 2.24 s | 2.25 s | 283 MB |
| Photo (JPEG/HEIC) | 1.89 s | 2.16 s | 2.20 s | 2.18 s | 223 MB |
| Screenshot PNG | 1.36 s | 1.77 s | 1.77 s | 1.63 s | 202 MB |

Concurrency (12 scanned PDFs, parallel worker processes):

| Workers | Throughput | Median latency | Max |
|---|---|---|---|
| 1 | 30.6 /min | 1.93 s | 2.09 s |
| 2 | 56.2 /min | 2.01 s | 2.52 s |
| 4 | 98.5 /min | 2.16 s | 2.31 s |

**Finding fixed during measurement:** before the change, Tesseract started one OpenMP thread per core, so two
parallel extractions oversubscribed the CPU — median 37.4 s, max 61.8 s (at the OCR timeout), 3.2 documents/min.
`OMP_THREAD_LIMIT=1` is now the default for OCR processes (an operator's own value is respected); OCR output was
byte-identical on the four documents compared, single-document latency +5–10%. Accuracy runs above were made before
this change; the outputs compared were identical. Extraction still runs inside the upload request (W22).
