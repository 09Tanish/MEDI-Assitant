# OCR deployment requirements (Phase 21, updated Phase 21B)

Everything runs on the application host. **No document, page image or text is sent to an external OCR or AI
service**, and no model is downloaded at run time (`docs/security/DOCUMENT_PROCESSING_SECURITY.md`).

## 1. Required components

| Component | Version tested | Licence | Install | Notes |
|---|---|---|---|---|
| Tesseract OCR + `eng` + `osd` data | 5.3.4 (Ubuntu 24.04) | Apache-2.0 | `apt-get install tesseract-ocr tesseract-ocr-eng` (pulls `osd`) | already in the `Dockerfile` |
| pytesseract | in `requirements.txt` | Apache-2.0 | pip | subprocess wrapper; every call has a timeout |
| PyMuPDF | 1.28.x | **AGPL-3.0** or Artifex commercial | pip | PDF parsing/rendering (since Phase 4). Network-service distribution under AGPL obliges source availability to users; a commercial licence is the alternative [LEGAL] (W08) |
| pdfplumber | in `requirements.txt` | MIT | pip | |
| opencv-python-headless | ≥ 4.9 (5.1.0.95 tested) | Apache-2.0; the wheel bundles FFmpeg (LGPL-2.1) listed in its `LICENSE-3RD-PARTY.txt` | pip | preprocessing; headless build needs no GUI libraries |
| numpy | ≥ 1.26 | BSD-3-Clause | pip | |
| pillow-heif | in `requirements.txt` | BSD-3-Clause (libheif LGPL) | pip | HEIC decoding (photos are refused in production; decoding is still used to classify the upload) |

## 2. Optional components (`requirements-ocr.txt`)

Only needed for `LAB_OCR_ENGINE=rapidocr` or `LAB_OCR_CROSSCHECK=rapidocr`. Not installed in the default image.

| Component | Version | Licence | Notes |
|---|---|---|---|
| rapidocr_onnxruntime | 1.2.3 | Apache-2.0 | PP-OCRv3 detection (2.4 MB), recognition (10.7 MB) and classifier (0.6 MB) ONNX models ship inside the wheel; no download at run time |
| onnxruntime | 1.2x–1.3x (1.32 tested) | MIT | CPU only |
| pyclipper, shapely, PyYAML, six | pinned by pip | MIT / BSD-3-Clause / MIT / MIT | rapidocr dependencies |

Measured cost of the cross-check (`docs/evaluation/PHASE21_OCR_BENCHMARK.md` §6–7): peak resident memory rose from
≈ 0.3–0.5 GB to ≈ 1.9 GB and per-page latency roughly doubled, so it is **off by default**.

## 2a. Optional PaddleOCR engine (`requirements-ocr-paddle.txt`, Phase 21B)

Only for `LAB_OCR_ENGINE=paddleocr` (or `LAB_OCR_CROSSCHECK=paddleocr`). Not in the default image.

| Component | Version tested | Licence | Notes |
|---|---|---|---|
| paddleocr | 3.8.0 | Apache-2.0 | |
| paddlepaddle (CPU) | 3.3.1 | Apache-2.0 | oneDNN is disabled in the adapter (it failed on the test CPU) |
| paddlex | 3.8.0 | Apache-2.0 | pulled in by paddleocr |
| PP-OCRv5_mobile_det, PP-OCRv5_mobile_rec | model cards: Apache-2.0 [LEGAL: confirm] | 4.8 MB, 17 MB | loaded **only** from `PREVENTVITAL_LAB_PADDLE_MODEL_DIR` |

Models tested (official PaddlePaddle Hugging Face repositories, fetched once, offline at run time):

| File | SHA-256 |
|---|---|
| `PP-OCRv5_mobile_det/inference.pdiparams` | `afa1820cb16c1fd0dad589d0f8b389139061c1ef6d68019685fd07be997dda5b` |
| `PP-OCRv5_mobile_det/inference.json` | `05feef1acb00aa4cd7362b15f7f501fc4f99d7b1fa73c1c871e0c7b1504b0f5c` |
| `PP-OCRv5_mobile_rec/inference.pdiparams` | `2460da90875937c94db97eba74ae3d9e5d4c4c57c42f1f41531c09a26bcc771a` |
| `PP-OCRv5_mobile_rec/inference.json` | `24587345250c7332d0fc6f9a44e794d078cdaeb64c302fef906f325619de2569` |

Installing these packages brings in OpenCV 4.10 and NumPy 2.3 (PaddleX dependencies), replacing the versions the
default image was tested with. All PaddleOCR measurements were taken in that environment; install it in a
separate worker image, not in the web image, and re-run the regression suite there.

Selecting PaddleOCR without `LAB_PADDLE_MODEL_DIR` is a start-up configuration error; a directory missing either
model fails the extraction with `ocr_unavailable`, never a download. Use greyscale profiles
(`LAB_PREPROCESS_SCAN=scan`, `LAB_PREPROCESS_PHOTO=photo`): binarisation reduced its recall from 0.894 to 0.758 on
the dev subset. Measured cost on 4 vCPUs: ≈ 1.8–2.0 GB peak memory and ≈ 7 s median per scanned page at
`LAB_PADDLE_DET_MAX_SIDE=1100` (`docs/research/OCR_TECHNOLOGY_COMPARISON.md` §5). Run it only in the queued worker.

## 3. Engines evaluated but not deployable from this build

| Engine | Status (Phase 21B) |
|---|---|
| docTR | evaluated (weights from `doctr-static.mindee.com`); no measurable benefit over Tesseract; evaluation only |
| Docling | evaluated as a table reconstructor; far lower recall on this benchmark; evaluation only |
| Surya | excluded: weights CC-BY-NC-SA-4.0 (non-commercial); not downloaded |
| OpenCV DNN text models (EAST/DB) | `opencv.org` / model zoo download: HTTP 403 (Phase 21); not re-attempted, PP-OCRv5 covers DB detection |
| Any cloud OCR (Google, Azure, AWS Textract) | **excluded by policy**: patient documents may not leave the host without a separately approved privacy framework |

## 4. Configuration

| Setting (`PREVENTVITAL_…`) | Default | Meaning |
|---|---|---|
| `LAB_EXTRACTOR` | `docintel` | `legacy` restores the pre-Phase-21 extractor (rollback) |
| `LAB_OCR_ENGINE` | `tesseract_psm4` | `tesseract` (PSM 6), `tesseract_psm4`, `rapidocr`, `paddleocr` (§2a) |
| `LAB_PADDLE_MODEL_DIR` | none | required for `paddleocr`; local model directory only |
| `LAB_PADDLE_DET_MAX_SIDE` | 1100 | PaddleOCR detection input size (320–4000) |
| `LAB_PROCESS_INLINE` | on; **off in production** | off: uploads are queued and a `lab-worker` process extracts them |
| `LAB_QUEUE_MAX_PER_USER` / `LAB_QUEUE_MAX_TOTAL` | 3 / 200 | active jobs; above them uploads get 429 `processing_queue_full` / 503 `processing_busy` |
| `LAB_MAX_ATTEMPTS` | 3 | attempts per report, including automatic recovery after a worker crash |
| `LAB_WORK_DIR` | `<LAB_STORAGE_DIR>/.work` | worker temporary files (private 0700 directory per job, removed afterwards) |
| `LAB_WORKER_MEMORY_MB` | 0 (no cap); **4096 in production** (Phase 24) | worker address-space cap (Linux `RLIMIT_AS`) |
| `LAB_OCR_CROSSCHECK` | none | second local engine compared on value cells; disagreement → mandatory check |
| `LAB_PREPROCESS_SCAN` / `LAB_PREPROCESS_PHOTO` | `scan_otsu` / `photo_otsu` | profiles in `DOCUMENT_PREPROCESSING.md` |
| `LAB_PHOTO_UPLOADS` | off; **forced off in production** | `MOBILE_REPORT_SCANNING.md` |
| `LAB_MAX_UPLOAD_BYTES` | 20 MiB | |
| `LAB_MAX_PDF_PAGES` | 20 | |
| `LAB_MAX_IMAGE_PIXELS` | 40 MP | decompression-bomb guard |
| `LAB_OCR_TIMEOUT_SECONDS` | 60 | per Tesseract call |
| `LAB_PROCESS_DEADLINE_SECONDS` | 240 | whole document |

An unknown extractor, engine or profile is a configuration error at start-up in every environment.

## 5. Capacity and the queued worker (W22, Phase 21B)

Production queues extraction (`LAB_PROCESS_INLINE=False`): the upload stores the encrypted original, creates a
job and returns **202** without reading the document (measured: p50 ≈ 10 ms, p95 ≈ 13 ms over 20 scanned-PDF
uploads, SQLite, test client; `tests/labs/test_phase21b_jobs.py::test_queued_upload_never_runs_ocr_in_the_request`).
Run one or more workers next to the web process:

```
deploy/entrypoint.sh worker      # supervised: restarts after a crash or hang (Phase 24)
```

Workers claim jobs with `SELECT … FOR UPDATE SKIP LOCKED` on PostgreSQL, hold a lease of
`LAB_PROCESS_DEADLINE_SECONDS + 60` s, and stop after the current document on SIGTERM. A job whose lease expires
(worker crash) is retried automatically up to `LAB_MAX_ATTEMPTS`; cancellation, report deletion, consent withdrawal
and account erasure are honoured even when they happen during extraction (the result is discarded).

Per-document measurements (4 vCPUs, idle): native PDF ≈ 0.01 s; scanned page or photo ≈ 2 s with Tesseract
(≈ 0.5 GB peak per worker), ≈ 7 s with PaddleOCR (≈ 2 GB). Four parallel Tesseract workers processed 98 scanned
pages per minute (Phase 21). Plan one worker per reserved core and set `LAB_WORKER_MEMORY_MB` above the engine's
peak. A load test at release volumes is still required (W22, Phase 25).

`OMP_THREAD_LIMIT` defaults to 1 for OCR processes. **Do not raise it on a multi-worker server:** with Tesseract's
default (one thread per core) two parallel extractions took 37 s median and reached the 60 s OCR timeout.

## 6. Operational checks

* `GET /api/ready` checks the database, encryption keys and report storage only; it does **not** check
  Tesseract. Verify `tesseract --version` in the image at deployment. Without Tesseract, image and scanned uploads
  fail with `ocr_unavailable` and nothing is guessed (text-layer PDFs still work).
* `/admin/assurance/document-intelligence` shows operational counts (status, class, failure code, routes,
  mandatory checks); counts 1–4 are suppressed. No patient values are shown.
* Logs contain report ids, classes, failure codes and timings only, never text, names or values
  (`tests/labs/test_docintel_security.py`).

## 7. Rollback

* Code rollback without schema change: set `LAB_EXTRACTOR=legacy`. New uploads then use the pre-Phase-21 extractor;
  stored provenance stays in place.
* Schema rollback below migration 0016 drops `lab_reports.analysis` and `lab_observations.evidence`: the source
  positions, preprocessing record and per-field verification state of existing reports are lost. Accounts, reports,
  values, corrections and confirmations are kept, and upgrading again leaves those columns empty
  (`tests/foundation/test_migrations.py::test_upgrade_preserves_existing_records_across_the_latest_migrations`).
  Take a backup before such a downgrade.
