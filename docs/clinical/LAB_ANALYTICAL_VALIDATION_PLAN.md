# Laboratory report extraction: analytical validation plan (Phase 9B)

Status key: **[VERIFIED]** measured here · **[PROPOSED]** not yet run · **[PENDING]** decision owed ·
**[UNAVAILABLE]** evidence absent · **[CLINICAL]/[LEGAL]** needs a clinician/lawyer.
Claim CLM-004 · capability `lab_report_extraction` · hazards HAZ-005 (wrong value, unit, decimal or range), HAZ-012 (disclosure),
and a proposed new hazard for mixed-patient reports (to be added to `governance/hazards.json` by the safety officer).

Analytical validation asks *"does the software copy what the printed report says, correctly?"*. It is separate
from clinical interpretation (`lab_interpretation_rules`, which stays gated and inactive).

## 1. Current pipeline [VERIFIED]

PR 2: upload → type/size/magic-byte checks → text layer (pdfplumber) or OCR (Tesseract, eng) → row parser
(`preventvital/labs/parser.py`) → catalogue match (`catalogue.py`, no invented LOINC codes) → normalisation
(`normalize.py`) → user review screen. The user must confirm every extracted value; originals are never
overwritten; report contents are never logged.

## 2. Synthetic challenge set [VERIFIED]

`tools/evaluate_lab_challenge.py` (`lab-challenge-1.0.0`) renders 10 deterministic, fictional reports in memory:
scientific-notation counts, unit spelling variants, missing fields, duplicate/conflicting rows, decimal commas,
a scanned lipid PDF, a PNG kidney panel, two photo-like noisy JPEGs (CBC, liver) and a two-page report whose pages
carry different patient names. 32 labelled analyte rows.

**Labelling correction (recorded):** in the first draft the expected unit for scientific-notation rows dropped the
`x10^n` multiplier. That was a label error, corrected before the baseline. The corrected label then exposed a
real defect.

### Results

| Metric (Wilson 95% CI) | Baseline | After fixes (**not independent**) |
|---|---|---|
| Critical-error-free rows | 30/32 (0.938) | **32/32 (1.0) [0.893, 1.0]** |
| Numeric value correct | 26/32 (0.813) | 26/32 (0.813) [0.647, 0.911] |
| Unit correct | 23/31 (0.742) | 25/31 (0.806) |
| Reference range correct | 23/31 (0.742) | 25/31 (0.806) |
| Sample date correct | 8/10 | 8/10 |
| Row precision (no invented rows) | 26/26 | 26/26 |
| Whole file exactly right | 7/10 | 8/10 |
| Different-patient pages warned | 0/1 | 1/1 |

By format (numeric value): digital PDF 16/16, multipage PDF 4/4, scanned PDF 3/3, PNG 3/3, **photo JPEG 0/6**.

The two baseline critical errors were `x10^3/uL` and `x10^5/uL` extracted as `/uL` — a 1000× or 100000× misreading
of white-cell and platelet counts. Fixed in `parser.py` (`_MULTIPLIER`: a multiplier token printed after the value
is kept as part of the unit). Duplicate patient names now set `patient_names_differ` and a non-blocking
`multiple_patient_names` warning.

Both photo reports end in `text_unrecoverable` / `ocr_timeout`: the system refuses rather than guessing, which is
the intended failure mode, but phone photos of reports are **not supported** today.

## 3. What is not known [UNAVAILABLE]

* Accuracy on real Indian laboratory reports (layouts from different labs, regional languages, stamps, tables
  split across pages). No real report has been processed.
* Accuracy of the catalogue match against a reference terminology; LOINC mapping is not licensed or reviewed
  **[LEGAL]** (LOINC licence terms allow use with attribution, but the mapping itself needs clinical review).
* Whether users correct errors on the review screen (usability protocol P-05).

## 4. Real-report validation protocol [PROPOSED]

1. **Ethics and data**: Institutional Ethics Committee approval and a data-sharing agreement with one or more
   laboratories; de-identified reports only; processing inside the partner's environment or on an encrypted,
   access-logged store; nothing enters the repository (`docs/research/RESEARCH_ETHICS_PLAN.md`).
2. **Sampling**: stratified by laboratory, report format (digital PDF / scan / photo), panel type (CBC, lipid,
   glucose/HbA1c, kidney, liver, thyroid) and language. Sample size is set by the statistician from the precision
   required for the critical-error rate **[PENDING: statistician]**; no number is fixed here.
3. **Reference standard**: two trained annotators transcribe each report independently into the label schema used
   by the challenge tool; disagreements adjudicated by a third; inter-annotator agreement reported.
4. **Primary endpoint**: critical-error rate per analyte row (value or unit wrong in a way that changes magnitude),
   with 95% CI. **Secondary**: field-level precision/recall, file exact match, refusal rate, per-format results.
5. **Acceptance criteria**: set **before** the study by the clinical safety officer **[PENDING: CLINICAL]**. This
   plan does not invent a threshold.
6. **Analysis**: `docs/research/STATISTICAL_ANALYSIS_PLAN.md` §3.
7. **Reporting**: STARD-AI-aligned items where applicable.

## 5. Release gate [VERIFIED]

`lab_report_extraction` is a `runtime_release_gate` capability since 2026-12-25 (`governance/capabilities.json`, `CHG-2026-046`; before: a
checklist only). Production reads no report until its gates have passed. It may not be described as clinically validated. Any parser
change is a tracked change (`tools/change_control.py`) and must re-run `tools/evaluate_lab_challenge.py` and
`tests/labs` before merge.
