# Extraction provenance (OCR-13)

Every observation produced by the Phase 21 extractor records where it came from, in
`lab_observations.evidence` (encrypted). The API exposes it to the owner as `observation.provenance`.

| Field | Meaning |
|---|---|
| `page` | 1-based page in the uploaded file |
| `bbox` | `[x0, y0, x1, y1]` of the whole row, in **original** document coordinates |
| `coordinate_space` | `pdf_points` (PDFs, also for OCR'd pages; 1/72 inch, origin top-left) or `image_pixels_after_exif_orientation` |
| `page_size` | `[width, height]` in the same space, so a UI can position highlights as percentages |
| `cells` | per column (`name`, `result`, `unit`, `range`, `flag`, `method`): text as read and its own box |
| `route` | `native_text` or `ocr` |
| `engine`, `engine_version` | for OCR pages |
| `association` | `header_columns` (aligned under a detected header) or `line_pattern` (fallback) |
| `identity` | identity class (`exact`, `candidate`, `method_dependent`, `ambiguous`, `unsupported`) and reason |
| `range_structure` | `two_sided`, `one_sided`, `stratified`, `categorical`, `qualitative`, `unparsed`, `absent` |
| `method`, `specimen` | printed text and `source` (`extracted`, `extracted_from_name`, `extracted_from_page`) or `not_printed` |
| `confidence` | six components and `calibrated: false` (see EXTRACTION_CONFIDENCE.md) |
| `uncertain_fields`, `required_fields` | highlighted / mandatory-check fields |
| `verified_fields`, `open_*` | what the user has verified, what is still open |
| `quarantined` | the page appears to belong to a different patient |

## Coordinate mapping

OCR pages are rendered (PDF at up to 300 dpi, capped by the pixel limit) and preprocessed. Each geometric step
(rotation, perspective warp, deskew, upscaling) multiplies a 3×3 matrix into `Transform.matrix`. Layout is computed
in the processed space, where rows are straight. Each OCR word also carries `orig`, its box mapped through the
inverse matrix and scaled back to PDF points. Row and cell boxes are the enclosing boxes of their words' `orig`
boxes. A perspective warp maps a rectangle to a quadrilateral; the stored box encloses it.

Tests: `tests/labs/test_docintel.py::test_deskew_estimate_and_coordinate_mapping`,
`test_orig_box_reports_original_coordinates`, `tests/labs/test_phase21_api.py::test_native_report_records_provenance_and_document_analysis`.

## Viewing the source

`GET /api/v1/labs/reports/<id>/pages/<n>/image` returns the page as PNG (≤1400 px wide) with `X-Render-Scale`;
`GET /api/v1/labs/reports/<id>/observations/<oid>/source` returns a padded crop around `bbox`. Both are owner-only,
audited, rate-limited and `no-store`. No URL is public or long-lived; nothing is cached on disk.

## Limits

* Reports processed by the legacy extractor or before migration 0016 have no evidence; the UI says so and does not
  draw a guessed box.
* The benchmark checks that boxes are present and inside the page. It does not measure box tightness against ground
  truth: the synthetic generator does not emit per-cell ground-truth boxes.
