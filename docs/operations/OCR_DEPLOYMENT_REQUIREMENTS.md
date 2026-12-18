# OCR deployment requirements (Phase 21)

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

## 3. Engines evaluated but not deployable from this build

| Engine | Blocker (exact) |
|---|---|
| PaddleOCR (paddle runtime) | `paddleocr.bj.bcebos.com` model download refused by the build proxy (HTTP 403); PP-OCRv3 is used through RapidOCR's bundled ONNX models instead |
| docTR | model weights on GitHub releases: HTTP 403 from the build proxy |
| Surya | Hugging Face weights: HTTP 401 (gated); licence restricts commercial use above a revenue threshold [LEGAL] |
| OpenCV DNN text models (EAST/DB) | `opencv.org` / model zoo download: HTTP 403 |
| Any cloud OCR (Google, Azure, AWS Textract) | **excluded by policy**: patient documents may not leave the host without a separately approved privacy framework |

## 4. Configuration

| Setting (`PREVENTVITAL_…`) | Default | Meaning |
|---|---|---|
| `LAB_EXTRACTOR` | `docintel` | `legacy` restores the pre-Phase-21 extractor (rollback) |
| `LAB_OCR_ENGINE` | `tesseract_psm4` | `tesseract` (PSM 6), `tesseract_psm4`, `rapidocr` |
| `LAB_OCR_CROSSCHECK` | none | second local engine compared on value cells; disagreement → mandatory check |
| `LAB_PREPROCESS_SCAN` / `LAB_PREPROCESS_PHOTO` | `scan_otsu` / `photo_otsu` | profiles in `DOCUMENT_PREPROCESSING.md` |
| `LAB_PHOTO_UPLOADS` | off; **forced off in production** | `MOBILE_REPORT_SCANNING.md` |
| `LAB_MAX_UPLOAD_BYTES` | 20 MiB | |
| `LAB_MAX_PDF_PAGES` | 20 | |
| `LAB_MAX_IMAGE_PIXELS` | 40 MP | decompression-bomb guard |
| `LAB_OCR_TIMEOUT_SECONDS` | 60 | per Tesseract call |
| `LAB_PROCESS_DEADLINE_SECONDS` | 240 | whole document |

An unknown extractor, engine or profile is a configuration error at start-up in every environment.

## 5. Capacity

Extraction runs inside the upload request (`LAB_PROCESS_INLINE`). Measured on 4 vCPUs, idle
(`docs/evaluation/PHASE21_OCR_BENCHMARK.md` §7): native PDF ≈ 0.01 s; a scanned page or photo ≈ 2 s (p95 ≈ 2.2 s);
peak resident memory ≈ 0.12–0.28 GB per worker (≈ 0.5 GB over a long evaluation run). Four parallel workers
processed 98 scanned pages per minute with ≈ 2.2 s latency.

`OMP_THREAD_LIMIT` defaults to 1 for OCR processes. **Do not raise it on a multi-worker server:** with Tesseract's
default (one thread per core) two parallel extractions took 37 s median and reached the 60 s OCR timeout.

Plan one worker process per core reserved for uploads, ≥ 0.5 GB RAM per concurrent extraction (≥ 2 GB if the
RapidOCR cross-check is enabled), and a reverse-proxy timeout above `LAB_PROCESS_DEADLINE_SECONDS`. A background
queue (W22) is required before high upload volumes.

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
