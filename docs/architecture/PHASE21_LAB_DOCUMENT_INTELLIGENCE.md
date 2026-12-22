# Phase 21 — Laboratory document intelligence: architecture

Baseline: `ab00afc` (Phase 20, PR #18). Stacked PR base: `feature/preventvital-phase20-data-quality`.
Authorization: `docs/quality/R1_BASELINE_DECISION.md` §6 (development only; no merge, deployment or clinical use).

## 1. What changed and what did not

Phase 21 adds `preventvital/labs/docintel/` and makes it the default extractor (`LAB_EXTRACTOR=docintel`). The
pre-Phase-21 extractor is kept unchanged as `LAB_EXTRACTOR=legacy` for rollback and comparison.

Unchanged by design:

* every observation is still validated by `labs.normalize.normalize` (one validation path, no duplicate rules);
* every observation still needs the patient's review and explicit confirmation of the report; nothing is confirmed,
  corrected or scored automatically;
* Phase 20 data-quality, compatibility and readiness logic consume the same stored records (`dataquality.model`);
* production still refuses photo uploads (`LAB_PHOTO_UPLOADS=False`, see §6).

## 2. Pipeline

```
upload (labs/files.py: type sniffing, size/page/pixel limits, encryption)
  └─ analyse_document(data, kind, cfg)                         docintel/pipeline.py
       1 classify          native_text_pdf | image_only_pdf | mixed_pdf | multi_page_report |
                           mobile_photograph | screenshot | scanned_image | unsupported   (classify.py)
       2 route per page    native text layer (PDF words with boxes) | OCR
       3 OCR page          quality.assess → preprocess.run(profile) → engines.run(engine)
                           words mapped to layout space (processed) and to the original (provenance)
       4 layout            header-column detection, row grouping, continuations, method lines   (layout.py)
       5 rows → raw obs    header_columns route; colon-list and line-pattern fallbacks
       6 per observation   normalize() + identity class + numeric/range checks + confidence      (values.py,
                           identity.py, confidence.py)
       7 document          multi-page analysis: page order, duplicates, mixed patients (pages.py)
  └─ service.process_report: stores raw observation (encrypted), evidence (encrypted), report analysis
     (encrypted); refresh_report() derives warnings including `needs_verification`
review UI (LabsPage → SourceVerification): page preview + highlights, per-field verify/correct, confirm
```

Failures are explicit codes with patient-facing messages: `ocr_unavailable`, `ocr_timeout`, `processing_timeout`,
`text_unrecoverable`, `no_results_found`, `not_a_lab_report`, `not_a_document_image`, `image_too_blurry`.

## 3. Data model (migration 0016)

| Column | Type | Content |
|---|---|---|
| `lab_reports.analysis` | EncryptedJSON | document class, coordinate space, per-page route, size, quality issues/messages, preprocessing steps with matrices, page findings, quarantined pages, printed fasting status / collection time (text as printed) |
| `lab_observations.evidence` | EncryptedJSON | page, bbox and per-cell boxes in original coordinates, route, engine and version, association, identity class, range structure, method/specimen (as printed, or `not_printed`), six confidence components, `uncertain_fields`, `required_fields`, extraction-only `field_warnings` |

Both columns take part in ownership (report owner only), encryption, key rotation, backup/restore and deletion.
`LabRevision` records `verified_fields` alongside corrections, so the audit trail shows what the user checked.

## 4. Two levels of uncertainty

* `uncertain_fields` — highlighted for the reviewer (includes established normalisation findings such as a missing
  unit or a method-dependent identity).
* `required_fields` — uncertainty only the extraction knows about (low OCR word confidence on a value, a row built
  by the fallback rather than a table header, an OCR'd name no catalogue entry confirms, OCR confusable characters,
  possible decimal shift, OCR damage in an interval, engine disagreement, mixed-patient page). While any required
  field is neither corrected nor explicitly verified, the observation carries the **blocking** warning
  `needs_verification` and the report cannot be confirmed with it included.

Text-layer PDFs therefore keep exactly the review rules they had before Phase 21; OCR adds mandatory checks.

## 5. Provenance and source viewing (OCR-13)

Boxes are stored in original-document coordinates: PDF points for PDFs, pixels after EXIF orientation for images.
OCR words are mapped back through the recorded preprocessing transform (`Transform.to_original`). The UI positions
highlights as percentages of `page_size`. Page images and crops are rendered on demand from the encrypted original
(see `docs/security/DOCUMENT_PROCESSING_SECURITY.md`).

## 6. Mobile photographs

The pipeline handles photos (orientation, page boundary, perspective, illumination, quality refusal for blur), but
production refuses photo uploads. Synthetic measurements alone cannot justify enabling them (Phase 21 instruction).
Decision and criteria: `docs/design/MOBILE_REPORT_SCANNING.md`.

## 7. Configuration

`LAB_EXTRACTOR`, `LAB_OCR_ENGINE` (`tesseract`, `tesseract_psm4`, `rapidocr`), `LAB_OCR_CROSSCHECK`,
`LAB_PREPROCESS_SCAN`, `LAB_PREPROCESS_PHOTO`, `LAB_PROCESS_DEADLINE_SECONDS`, each overridable through
`PREVENTVITAL_LAB_*`. Unknown values raise `ConfigError` in every environment.

## 8. Phase 20 integration (OCR-15)

`dataquality.model.lab_method()` passes printed method, specimen, fasting status and collection time to the
compatibility checks, marked `extracted_from_report_unverified`. Anything not printed stays `not_recorded`;
unknown is never assumed equal to, or different from, a known method. Views are computed from the current
record, so a correction is reflected immediately; there is no cached data-quality result to go stale.

## 8a. Concurrency and interruption

* Every edit of one report (field correction, "Matches report" verification, metadata edit, confirmation) first
  locks the report row and re-reads the rows it changes (`labs/service.py::_lock_for_edit`), so simultaneous
  requests run one after another: none is silently dropped and each revision gets its own sequence number.
  Without the lock, PostgreSQL lost one of two simultaneous verifications
  (`tests/labs/test_phase21_postgres.py::test_concurrent_edits_of_one_observation_both_survive_on_postgres`, which
  fails with the lock removed). Change record CHG-2026-015.
* A crash during extraction leaves the report `failed` with no observations and no analysis; the stored original
  is untouched and the report can be processed again (SQLite and PostgreSQL tests).
* Warnings derived during processing are paired with rows by position, because new rows have no ids until the
  session flushes (see `docs/evaluation/PHASE21_OCR_BENCHMARK.md` §5a).

## 8b. Phase 21B

Asynchronous extraction, the optional PaddleOCR engine, engine-aware mandatory checks and the v2 hold-out:
`docs/architecture/PHASE21B_OCR_COMPLETION.md`.

## 9. Related documents

Research: `docs/research/OCR_TECHNOLOGY_COMPARISON.md`, `INDIAN_LAB_REPORT_FORMATS.md`.
Data: `docs/data/DOCUMENT_PREPROCESSING.md`, `MEDICAL_TABLE_EXTRACTION.md`, `EXTRACTION_CONFIDENCE.md`,
`EXTRACTION_PROVENANCE.md`. Design: `docs/design/MOBILE_REPORT_SCANNING.md`, `REPORT_VERIFICATION_UX.md`.
Evaluation: `docs/evaluation/PHASE21_OCR_BENCHMARK.md`. Security: `docs/security/DOCUMENT_PROCESSING_SECURITY.md`.
Standards: `docs/standards/LOINC_REVIEW_WORKSHEET.md`. Operations: `docs/operations/OCR_DEPLOYMENT_REQUIREMENTS.md`.
