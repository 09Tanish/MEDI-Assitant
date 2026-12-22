# Document processing security (Phase 21, OCR-18)

Status: engineering controls with automated tests. **Not** a penetration test, not a production security sign-off,
and no claim of DPDP compliance. Production keeps `LAB_PHOTO_UPLOADS=False` and lab storage disabled unless
configured (unchanged).

## 1. Where documents go

* **Local processing only.** Every engine runs in-process or as a local subprocess (Tesseract). No report, page
  image, crop or extracted text is sent to an external OCR or AI provider. RapidOCR's PP-OCR models ship inside the
  `rapidocr_onnxruntime` wheel and load from disk; nothing is downloaded at run time.
* The original upload is stored once, encrypted (Fernet, `labs/files.py`), under a random name. Preprocessing
  produces new in-memory arrays only; the original bytes are never modified or re-saved.
* Page previews and source crops (`GET /labs/reports/<id>/pages/<n>/image`,
  `GET /labs/reports/<id>/observations/<id>/source`) are rendered on request from the encrypted original. They are
  owner-only (another user gets 404 and an `authz.cross_user_denied` audit event; anonymous users get 401),
  rate-limited (`lab_source_view`, 600/hour), audited (`lab.report.page_view`, `lab.observation.source_view`, page
  number only), and served with `Cache-Control: no-store`, `Content-Security-Policy: default-src 'none'; sandbox`,
  `X-Content-Type-Options: nosniff`. There are no public or signed URLs and nothing is written to disk.

## 2. Hostile or broken inputs

| Threat | Control | Test |
|---|---|---|
| Oversized upload | `LAB_MAX_UPLOAD_BYTES` (20 MiB), rejected before parsing | `tests/labs/test_files.py` |
| Too many pages | `LAB_MAX_PDF_PAGES` (20); preview refuses pages outside it | `test_files.py`, `test_docintel_security.py` |
| Decompression bomb | `LAB_MAX_IMAGE_PIXELS` (40 MP) checked from the header before decode; PDF render DPI lowered until the page fits; preprocessing upscaling capped by the same limit | `test_files.py`, `test_docintel_security.py::test_rendered_preview_size_is_bounded` |
| Malformed PDF | Upload validation rejects (`corrupt_file`); docintel also fails closed with `text_unrecoverable` if an unopenable PDF reaches it | `test_docintel_security.py::test_malformed_pdf_fails_closed` |
| Truncated image | `corrupt_file` | `test_docintel_security.py`, `test_files.py` |
| Password-protected PDF | rejected (`encrypted_pdf`) | `test_files.py` |
| Slow input (OCR stall) | per-call `LAB_OCR_TIMEOUT_SECONDS` (60) and whole-document `LAB_PROCESS_DEADLINE_SECONDS` (240) → `ocr_timeout` / `processing_timeout` | `test_docintel.py::test_deadline_is_enforced` |
| Crash mid-extraction | report marked `failed` (`extraction_error`), no partial observations or analysis written, original kept for retry | `test_phase21_api.py::test_interrupted_extraction_can_be_reprocessed` |
| Bad stored region | crops require four finite numbers inside the page | `test_docintel_security.py::test_render_rejects_bad_pages_and_regions` |
| Non-document image | classified `unsupported` (relative page area and absolute paper-brightness floor) → `not_a_document_image` | `test_docintel.py::test_dark_non_document_image_is_unsupported` |

Isolation: Tesseract runs as a subprocess with a timeout; PDF parsing (PyMuPDF) and ONNX inference run in the web
worker process. There is **no** sandbox (seccomp, separate container or user) around the parsers. A parser memory-
safety bug would run with the application's privileges. This is recorded as a residual risk (hazard register,
weakness W08/W18); a separate low-privilege worker is the recommended mitigation before any deployment that accepts
uploads from the public.

## 3. Logs, audit and stored data

* No report content, file name, patient name, value or OCR text is logged. `log.exception` on extraction failure
  logs a stack trace without report data. Tests: `test_docintel_security.py::test_no_report_content_in_logs`,
  `test_api.py::test_no_report_content_in_logs_or_audit`.
* `lab_reports.analysis` and `lab_observations.evidence` (migration 0016) are `EncryptedJSON` columns: encrypted at
  rest, included in key rotation (`cli.py` `_LAB_ENCRYPTED`), backup/restore and per-report deletion. Test:
  `test_phase21_api.py::test_new_columns_are_encrypted_at_rest`, `test_delete_removes_analysis_and_page_access`.
* Patient names and report numbers found on pages are used only to detect mixed-patient documents and are kept as
  keyed fingerprints, never as text (`docintel/pages.py`). Test: `test_mixed_patient_page_is_quarantined_without_storing_names`.
* The research dashboard shows only aggregate counts (counts from 1 to 4 suppressed); no ids, names or values.

## 4. Licences of the processing stack

Read from the installed packages' metadata on 2026-12-18; re-check before any distribution.

| Component | Version | Licence | Note |
|---|---|---|---|
| PyMuPDF | 1.28.6 | **AGPL-3.0** or Artifex commercial | Already a dependency before Phase 21 (W08). Network use of an AGPL program triggers source-offer obligations; a commercial licence or a replacement is needed before any closed or hosted distribution. [LEGAL] |
| Tesseract OCR + pytesseract | 5.3.4 / Apache-2.0 | Apache-2.0 | system package; `eng` traineddata |
| opencv-python-headless | 5.1.0.95 | Apache-2.0 | wheel bundles third-party libraries listed in its `LICENSE-3RD-PARTY.txt`, including FFmpeg libraries (LGPL) [LEGAL] |
| rapidocr_onnxruntime (PP-OCRv3 det/rec/cls models) | 1.2.3 | Apache-2.0 | optional engine |
| onnxruntime | 1.32 | MIT | |
| pdfplumber | 0.11.11 | MIT | |
| pyclipper, shapely | | MIT, BSD-3-Clause | RapidOCR dependencies |
| rapidfuzz | 4.0.1 | MIT | evaluation tooling only |

Not used: docTR weights and Surya could not be downloaded (GitHub releases 403; Hugging Face 401). Surya's model
licence also restricts commercial use. PaddleOCR's own download host and opencv.org were refused by the network
proxy. See `docs/research/OCR_TECHNOLOGY_COMPARISON.md`.

## 5. Dependency advisories

`pip-audit` reports the same two pre-existing advisories as Phase 20 (chromadb, orjson; W08). No new advisory was
introduced by the Phase 21 packages at the time of the scan. `bandit -lll` reports no high-severity finding.

## 5a. Phase 21B: background worker and optional engine

* **Queued extraction.** Production uploads are stored encrypted and queued. A separate `lab-worker` process
  extracts them; the web request never reads the document.
* **Queue bounds.** 3 active jobs per user (429) and 200 overall (503), checked before anything is stored.
  Optional per-worker address-space cap.
* **Temporary files.** Each job gets a private 0700 directory under `LAB_WORK_DIR`, removed in every outcome.
  Leftovers from a crash are removed when the worker starts.
* **Discarding results.** The result is written only after the worker re-checks, under lock, the lease, the
  cancellation request, the report status and the patient's consent. A report deleted, cancelled, withdrawn from
  consent or erased with its account during extraction stores nothing. Tested on SQLite and PostgreSQL 16.
* **Idempotency keys.** Stored only as a per-user HMAC derived from the application secret, so a key cannot link
  uploads across users.
* **No report content in queue records.** Job rows and audit events hold codes, attempt counts and timings only.
* **PaddleOCR (optional) runs offline.** It loads models only from `LAB_PADDLE_MODEL_DIR` and disables the model
  source connectivity probe. An incomplete directory fails as `ocr_unavailable`, never as a download.
* **Evaluation-only engines.** docTR and Docling ran only in isolated evaluation environments and cannot be
  selected by the application. Surya was not downloaded (licence).

## 6. Open items

* Parser isolation (separate low-privilege worker) — not implemented.
* PyMuPDF AGPL decision — open [LEGAL].
* No fuzzing campaign was run; the malformed-input tests are a small fixed set.
