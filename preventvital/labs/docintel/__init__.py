"""
Phase 21: laboratory document intelligence (OCR-01 to OCR-20).

This package extends the existing laboratory pipeline (preventvital/labs); it does not replace it. Every observation
it produces still goes through `labs.normalize.normalize` (structural validation, catalogue mapping) and the existing
review and confirmation workflow. Nothing here confirms a value, corrects an uncertain number, or infers a unit,
reference interval or method that is not printed.

Modules
  classify     document-type classification and route selection (OCR-01)
  quality      photograph/scan quality assessment with patient-facing feedback (OCR-02)
  preprocess   bounded, recorded image transformations with coordinate mappings (OCR-03)
  engines      local OCR engine adapters: Tesseract (baseline) and RapidOCR / PP-OCR ONNX (OCR-04)
  layout       word-level table reconstruction: header columns, rows, continuations (OCR-05)
  pages        multi-page analysis: order, duplicates, missing pages, mixed patients, dates (OCR-06)
  identity     biomarker identity classes over the catalogue (OCR-08)
  values       numeric uncertainty, qualitative results, reference-interval structure (OCR-09, OCR-10)
  confidence   field-level confidence and abstention (OCR-12)
  pipeline     analyse_document(): the end-to-end route with provenance (OCR-13)
"""
DOCINTEL_VERSION = "labs-docintel-1.0.0"
