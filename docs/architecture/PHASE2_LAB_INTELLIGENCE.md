# Phase 2 (PR 2): Lab Report Intelligence

Status: implemented on branch `feature/preventvital-phase2-labs`, stacked on PR 1 (`feature/preventvital-phase1-foundation`).
The "VITA & Vital Score AI Upgrades Implementation Plan" was not available to this work, so items that depend on it are marked **[SPEC]**. Items that need legal review are marked **[LEGAL]**.

## 1. What this phase does, and what it deliberately does not do

**Does:**
* Signed-in users who have given **both** `health_data_storage` and `lab_report_processing` consent can upload a PDF, JPG/JPEG, PNG or HEIC lab report (one file, ≤ 20 MB).
* Text is extracted **locally**: the PDF text layer and tables come from PyMuPDF; scanned pages and photos go through Tesseract OCR.
* The parser pulls out report metadata and result rows.
* Results are mapped to a 13-test catalogue. Units are recognised and converted using documented factors.
* Structural problems are flagged.
* The user reviews each value against the original, corrects it, and confirms it. Only confirmed results reach history.

**Does not:**
* It never decides whether a value is normal, abnormal, high, low, good or bad. It has no clinical thresholds, no physiological plausibility limits, no risk rules and no scoring.
* The only flag shown is the **laboratory's own printed flag** (H, L, `*`), transcribed as `printed_flag`.
* No LLM is involved anywhere in the lab pipeline. No report, text or value is sent to an external service.

## 2. Pipeline

```
upload (multipart, 1 file)
  → files.inspect_upload    magic-byte type check, extension must match, size, PDF page count,
                            encrypted/corrupt PDF, image pixel limits, decompression bombs
  → EncryptedFileStore.put  Fernet-encrypted, random 128-bit file name, mode 0600, atomic write
  → LabReport(uploaded) + LabExtractionJob(queued)
  → pipeline.run_extraction (inline by default; `process-lab-reports` CLI when LAB_PROCESS_INLINE=0)
      textract.extract_text   per page: native text (≥25 chars) incl. find_tables() rows, in reading order;
                              otherwise render (dpi capped by pixel limit) → Tesseract (psm 6, timeout)
                              images: EXIF-orient, grayscale, upscale small images → Tesseract
                              explicit failures: ocr_unavailable | ocr_timeout | text_unrecoverable
      parser.ReportParser     metadata (lab, patient name, age/sex, sample date) + result rows
      normalize.normalize     catalogue mapping, number/unit/range parsing, unit conversion, warnings
      normalize.cross_check   duplicates and conflicting values within the report
      → no rows: no_results_found
  → LabReport(review_required | failed), LabObservation rows (raw + normalized, encrypted)
  → user review: compare with /file, correct (PATCH), set sample date, exclude rows
  → confirm: all-or-nothing; blocking warnings must be fixed or the row excluded
  → LabObservation(confirmed) with an immutable ConfirmedObservation snapshot
  → GET /labs/observations   the only read path for later engines
```

### Scanned vs text pages
A PDF page is treated as text when its text layer yields at least 25 non-space characters. A page with no text, no images and no drawings is skipped as blank. Every other page is rendered and OCR'd. `stats` records `text_pages`, `ocr_pages`, `table_rows` and the mean OCR word confidence. Reports may mix both kinds of page.

### Parsing rules (deterministic, no ML)
* A line becomes a result candidate only when it has a name followed by a standalone value, **and** at least one of: a recognised or unit-like unit, a printed range, or a catalogue test name.
* If a catalogue test name is followed directly by a token that contains digits but is not a valid number, that token is kept as the value. Example: OCR reading "2.1" as "2A". The row is then blocked with `invalid_number`, and the parser never falls through to a later number such as the range's lower bound.
* Everything read is kept verbatim in `RawObservation`: printed name, value text, unit text, range text, flag text, page, source (`pdf_text`/`pdf_table`/`ocr`), source line and line confidence.

### Data layers (never overwrite each other)
| Layer | Model | Changed by | Purpose |
|---|---|---|---|
| raw | `RawObservation` | nobody after extraction | exactly what was read, with provenance |
| normalized | `NormalizedObservation` | nobody (derived from raw) | machine mapping and conversion |
| user_values | dict | user corrections (each one also a `lab_revisions` row) | corrections on top of raw |
| effective | `NormalizedObservation` | recomputed | normalize(raw + user_values); shown in review |
| confirmed | `ConfirmedObservation` | set once at confirmation | the only layer later engines read |

Pydantic models are strict (`strict=True, extra="forbid"`, frozen for extraction output). API inputs (`ObservationCorrection`, `MetadataCorrection`, `ConfirmRequest`) reject unknown fields and wrong types.

## 3. Test catalogue (`preventvital/labs/catalogue.json`, v0.1.0)

| id | Canonical unit | Other units (conversion) | LOINC |
|---|---|---|---|
| hba1c | % | mmol/mol (IFCC→NGSP: % = 0.09148 × mmol/mol + 2.152) | 4548-4 |
| glucose_fasting | mg/dL | mmol/L (× 18.016) | 1558-6 |
| cholesterol_total | mg/dL | mmol/L (× 38.67) | 2093-3 |
| ldl_cholesterol | mg/dL | mmol/L (× 38.67) | **none**: the code depends on the method (calculated vs direct) |
| hdl_cholesterol | mg/dL | mmol/L (× 38.67) | 2085-9 |
| triglycerides | mg/dL | mmol/L (× 88.57) | 2571-8 |
| hemoglobin | g/dL | g/L (× 0.1) | 718-7 |
| creatinine | mg/dL | µmol/L (× 0.011312) | 2160-0 |
| alt | U/L | µkat/L (× 60) | 1742-6 |
| ast | U/L | µkat/L (× 60) | 1920-8 |
| tsh | µIU/mL | mIU/L (identical) | 3016-3 |
| vitamin_d_25oh | ng/mL | nmol/L (× 0.4006) | 62292-8 |
| vitamin_b12 | pg/mL | pmol/L (× 1.3554) | 2132-9 |

* **All LOINC codes and conversion factors are `PENDING_REVIEW`** by a clinical biochemist / terminology owner before any downstream use **[SPEC]**. Codes were included only where one common serum/plasma mass-concentration code exists. Where the method or specimen changes the code, no code was guessed (LDL).
* Bare "Glucose" is **not** an alias of fasting glucose: whether the sample was fasting cannot be known from the name. Bare "Vitamin D" maps to 25-OH vitamin D at confidence 0.85, with a note.
* Name matching order: exact alias → OCR-variant (`l/i→1`, `o→0`, confidence × 0.9, `fuzzy_mapping` warning) → difflib ratio ≥ 0.90 on names of 5+ characters (confidence scaled, `fuzzy_mapping` warning) → unmapped.
* **Unmapped tests are kept** (`unmapped_test` warning) and can be confirmed for the user's record. They are never `scorable`.
* The catalogue contains **no reference ranges, bands, cut-offs or critical values.** A test checks this.

## 4. Validation warnings (structural only)

| Code | Blocks confirmation | Meaning |
|---|---|---|
| missing_test_name | yes | empty name |
| missing_value | yes | no value |
| invalid_number | yes | value is not a number |
| missing_sample_date (report) | yes | sample date not found or not entered |
| ambiguous_decimal | no | a lone comma was read as a decimal point |
| missing_unit / unrecognized_unit / unit_not_expected_for_test | no | unit problems (no conversion is done) |
| invalid_reference_range / missing_reference_range | no | printed range unreadable or absent |
| unmapped_test / fuzzy_mapping | no | catalogue mapping problems |
| conflicting_values / duplicate_candidate | no | same test more than once in a report |
| low_confidence | no | heuristic confidence < `LAB_LOW_CONFIDENCE` (0.80) |
| sample_date_day_first_assumed (report) | no | an ambiguous date like 12/03/2026 was read as day-first |
| no_patient_name (report) | no | no name found on the report |
| unread_lines (report) | yes | lines that may hold a result were not read and nobody has dealt with them yet |
| unread_lines_not_checked (report) | no | the report was read before this check existed |

No warning compares a value with any range or limit.

The confidence score is a transparent heuristic: OCR line confidence (0.97 for native text), multiplied by fixed discounts for structural doubts and by √(mapping confidence). It is **not calibrated**. A user correction sets the line confidence to 1.0, because the user has checked the row.

`scorable` = mapped test + numeric canonical value + no comparator (`<`, `>`). It only marks results that a future, **approved** engine could consider **[SPEC]**. Nothing consumes it yet.

## 5. Workflow states

```
uploaded → processing → review_required → confirmed
                     ↘ failed
(any) → deleted   (tombstone row: status, timestamps, content_type, size; all content removed)
```
* Corrections and metadata edits are allowed only in `review_required`. Confirmed reports are locked (409).
* Confirmation is all-or-nothing. If any included row still has a blocking warning, nothing changes and the response lists the problems.
* Re-entering a day-first-assumed date confirms the reading and clears that warning.

## 6. API (`/api/v1/labs`)

Every route needs a signed-in session. Every non-GET request needs `X-CSRF-Token`. Every route except `DELETE` needs both consents (403 `consent_required` with `missing_consents`). Routes return 503 `labs_unavailable` when `LAB_STORAGE_DIR` is not configured. Another user's ids answer **404** and are audited as `authz.cross_user_denied`.

| Method & path | Body | Success | Errors |
|---|---|---|---|
| `GET /labs/catalogue` | – | `{version, review, tests[]}` | 401 |
| `POST /labs/reports` | multipart, one `file` | 201 `{report, notices}`; `notices` may hold `duplicate_upload` | 400 `one_file_required` / `empty_file` / `corrupt_file` / `encrypted_pdf` / `too_many_pages` / `image_too_large` / `image_too_small`; 413 `file_too_large`; 415 `unsupported_type` / `type_mismatch`; 409 `report_limit_reached`; 429 |
| `GET /labs/reports` | – | `{reports[]}` (deleted reports excluded) | |
| `GET /labs/reports/<id>` | – | `{report}` with `metadata.{extracted,corrections,effective,confirmed}`, `warnings[]`, `blocking_warnings[]`, `stats`, `unread_lines.{checked,open,lines[]}` | 404 |
| `GET /labs/reports/<id>/status` | – | `{id, status, error_code, error_message}` | 404 |
| `GET /labs/reports/<id>/file` | – | original bytes; PDFs as attachment, images inline; `Cache-Control: no-store`, sandbox CSP | 404 |
| `GET /labs/reports/<id>/observations` | – | `{observations[]}`: `raw`, `corrections`, `effective`, `confirmed`, `warnings[]`, `blocking_warnings[]`, `confidence`, `source_page`, `status` | 404 |
| `GET /labs/reports/<id>/revisions` | – | `{revisions[]}`: `sequence, kind, observation_id, changes{field:{from,to}}, reason, created_at` | 404 |
| `PATCH /labs/reports/<id>/observations/<obs_id>` | any of `test_id` (catalogue id, or `null` = not a catalogue test), `printed_name`, `value`, `unit`, `reference_range`, `reason` (all strings) | `{observation, report}` | 400 `invalid_field` / `unknown_fields` / `unknown_test` / `no_changes`; 409 `invalid_state` |
| `POST /labs/reports/<id>/observations` | `printed_name`, `value`, optional `unit`, `reference_range`, `page`, `line_id` (the unread line it was typed from) | 201 `{observation, report}`; the result is marked as typed by the person | 400, 409 `invalid_state` |
| `POST /labs/reports/<id>/unread-lines` | `line_ids: [...]`, or `all: true` for every open line: the person says that they hold no result | `{report}` | 400, 409 `invalid_state` |
| `PATCH /labs/reports/<id>/metadata` | `sample_date` (YYYY-MM-DD, not future), `lab_name` | `{report}` | 400, 409 |
| `POST /labs/reports/<id>/confirm` | `{"exclude": [obs_id…]}` (optional) | `{report, observations}` | 409 `unresolved_warnings` (`observations: {id: [codes]}`, `report: [codes]`), `nothing_to_confirm`, `invalid_state`; 400 `unknown_observation` |
| `DELETE /labs/reports/<id>` | – | `{deleted: true}` | 404 |
| `GET /labs/observations[?test_id=]` | – | `{observations[]}`: confirmed only, newest sample first | 400 `unknown_test` |

Errors use the PR 1 format: `{"error": message, "code": code, ...}`.

## 7. Security and privacy controls

* **Upload safety.** The type comes from magic bytes, and the extension must agree. Other controls:
  * `MAX_CONTENT_LENGTH` is raised only on this route, to limit + 64 KB; elsewhere it stays 64 KB. At most 4 form parts are allowed.
  * Page limit 20. Pixel limit 40 MP, checked from the header before decoding; Pillow DecompressionBomb is treated as an error.
  * Minimum image side is 200 px. Rendering dpi is capped by the pixel limit.
  * The OCR timeout is 60 s. Encrypted PDFs are rejected. MuPDF error output is disabled.
  * Rate limit: 20 uploads per hour per user. Quota: 500 stored reports per user.
* **Storage.** Files are Fernet-encrypted with the PR 1 keyring, stored under random hex names validated against a strict regex. The path must resolve inside the storage directory, so no traversal is possible. Files are 0600 in a 0700 directory. The original filename is stored encrypted and is never used on disk.
* **Database.**
  * Encrypted: every column holding report content (filename, metadata layers, raw/normalized/user/confirmed values, revision changes and reasons). The catalogue `test_id` is not stored in plaintext either; it lives inside the encrypted JSON.
  * Plaintext: workflow status, counts, warning codes, confidence, page numbers and timestamps.
  * `content_hmac` is a keyed HMAC, used only for the duplicate-upload notice.
* **Logging and audit.** No report content is logged; a test checks the logs and audit details for synthetic names and values. Audit actions:
  * `lab.report.upload`, `lab.report.process`, `lab.report.list`, `lab.report.view`, `lab.report.file_download`
  * `lab.observations.read`, `lab.observation.correct`, `lab.report.metadata_correct`, `lab.report.confirm` (also `rejected`)
  * `lab.report.delete`, `lab.history.read`, `lab.consent_missing`, `authz.cross_user_denied`

  Details hold only counts, codes, content type and size. On SQLite, audit rows written after a lab write are queued and stored once the transaction commits, so the write lock is not held while they are written.
* **Deletion.**
  * A user's DELETE removes the file, observations and revisions, and keeps a content-free tombstone. It works without consent.
  * Withdrawing `lab_report_processing`, or `health_data_storage` (which cascades), erases **all** the user's lab rows and files.
  * Account erasure (`@on_account_erasure`) does the same.
  * Files are removed only after the database change commits.
* **Key rotation.** `flask preventvital rotate-encryption` now also re-encrypts lab columns and stored files.
* **Frontend.** `/labs` is a static template. `static/js/labs.js` writes server data with `textContent` only, uses no inline script (strict CSP), sends CSRF on every write, and shows unticked consent boxes.
* **Anonymous MediBot is unchanged.** The chat needs no account; the only addition is a sidebar link to `/labs`.

## 8. Configuration

| Setting | Default | Notes |
|---|---|---|
| `PREVENTVITAL_LAB_STORAGE_DIR` | dev/test: `<db dir>/lab_files`; **prod: unset → labs disabled (503)** | must be persistent, backed-up, encrypted-at-rest storage |
| `LAB_MAX_UPLOAD_BYTES` | 20 MB | |
| `LAB_MAX_PDF_PAGES` | 20 | |
| `LAB_MAX_IMAGE_PIXELS` | 40,000,000 | also caps the render dpi |
| `LAB_OCR_DPI` / `LAB_OCR_TIMEOUT_SECONDS` | 300 / 60 | |
| `LAB_LOW_CONFIDENCE` | 0.80 | heuristic, uncalibrated |
| `LAB_PROCESS_INLINE` | true | false → run `flask --app app preventvital process-lab-reports` |
| rate limit `lab_upload` | 20 per hour per user | |

System dependency: `tesseract-ocr` (+ `tesseract-ocr-eng`). Without it, text PDFs still work, and images and scanned pages fail with `ocr_unavailable`.

## 9. Evaluation (synthetic only)

`tools/lab_samples.py` renders 7 fictional reports with PyMuPDF's built-in font:
* a text PDF, a ruled-table PDF and an image-only scanned PDF
* PNG, JPEG and HEIC photos-of-page
* an edge-case PDF: mmol/mol, comparator, decimal comma, unmapped test, conflicting duplicate, missing date and a bare "Glucose" row

The files and `labels.json` are committed in `samples/lab_reports/`. `tools/evaluate_lab_extraction.py` reports field-level precision, recall and file-level exact match.

Result on this machine (Tesseract 5.3.4, PyMuPDF 2.2), 7 files, 27 labelled rows:

| field | precision | recall |
|---|---|---|
| printed_name | 1.000 | 0.963 |
| value | 0.962 | 0.926 |
| unit | 0.923 | 0.923 |
| reference_range | 1.000 | 1.000 |
| flag | 1.000 | 0.909 |
| **overall** | **0.974** | **0.948** |
| file-level exact match | | 0.571 (4/7) |

The misses:
* OCR on the JPEG read "2.1" as "2A". The parser kept it, and validation blocks it.
* OCR read the printed flag "L" as "E" on the JPEG, so the flag was dropped.
* OCR read "uIU/mL" as "ulU/mL" twice. The raw text is kept as read; the unit registry now resolves that spelling to µIU/mL.
* The bare "Glucose" row with no unit is intentionally not extracted.

**These numbers say nothing about real-world accuracy.** The samples are clean renders of one layout family. No claim of 98% (or any) real-world extraction accuracy is made. That needs a representative, consented, de-identified evaluation set of real reports (phone photos, skewed scans, multi-column layouts, regional labs, Hindi and other languages), with an agreed labelling protocol **[SPEC]/[LEGAL]**.

## 10. Tests

`tests/labs/` (synthetic data only):
* `test_extraction.py`: text PDF, tables, scanned OCR, PNG, JPEG, HEIC, missing Tesseract, blank and no-result failures, edge cases, missing values/units, the no-classification guarantee, catalogue rules, number/range/date parsing.
* `test_files.py`: type sniffing, mismatch, empty, oversize, corrupt, encrypted PDF, page limit, pixel limits, decompression bomb, encrypted storage, random names, 0600, path traversal, file key rotation.
* `test_api.py`:
  * auth and consent; labs disabled without storage
  * upload flow, image OCR, original file, upload rejections, oversize, CSRF, rate limit, failed processing, duplicate notice
  * encryption at rest; no content in logs or audit; cross-user access (every route); observation/report binding
  * corrections and history, test remapping, invalid corrections, the confirmation gate, history and locking, unconfirmed exclusion, exclusions
  * deletion, delete without consent, both consent withdrawals, account erasure
  * deferred CLI processing, lab key rotation, the CSP of the `/labs` page, the anonymous chatbot regression, the catalogue
* `test_evaluation.py`: the committed samples match the generator; metrics are well formed.
* `tests/foundation/test_migrations.py`: now expects revision 0003, checks lab tables, the 0003→0002 downgrade, and model/migration parity including lab models (SQLite always, PostgreSQL in CI).

Results:
* Local (Python 3.13, Tesseract 5.3.4): 221 passed, 1 skipped (PostgreSQL test, no URL); with a disposable PostgreSQL 16: 222 passed.
* GitHub Actions (Python 3.12, postgres:16 service, Tesseract 5.5.0): **222 passed** on both the push and pull_request runs of commit `a8e0bac`.
* The lab workflow was also run end to end against PostgreSQL and in headless Chromium on the `/labs` page.

## 11. Open items

* Clinical biochemist / terminology review of the catalogue, LOINC codes and conversion factors **[SPEC]**.
* A representative, consented evaluation dataset, and target accuracy figures **[SPEC]/[LEGAL]**.
* Lab notice text `0.2-draft` needs legal review **[LEGAL]**.
* Patient-name mismatch handling (a report for a family member): currently shown only. The policy is **[SPEC]/[LEGAL]**.
* Retention period for tombstones and original files **[LEGAL]**.
* **PyMuPDF is AGPL-3.0.** Running it in a network service triggers source-offer obligations unless a commercial licence is bought **[LEGAL]**.
* OCR languages other than English; handwriting is out of scope.
* Background job queue for production scale: inline processing ties up a worker for up to the OCR timeout.
* Antivirus scanning of uploads is not implemented. Files are never executed or served in-origin as active content.
* Restoring a backup must re-apply deletions to both the database and the lab file store.
