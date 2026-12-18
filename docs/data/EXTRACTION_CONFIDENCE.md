# Extraction confidence and abstention (OCR-12)

Implementation: `preventvital/labs/docintel/confidence.py` (`labs-confidence-1.0.0`). Results:
`docs/evaluation/PHASE21_OCR_BENCHMARK.md` and `docs/evaluation/phase21_ocr_results.json` (synthetic only).

## 1. What is recorded per observation

Six components, stored in `lab_observations.evidence.components` (encrypted): `text_recognition` (mean OCR word
confidence of the row), `table_association`, `identity`, `numeric` (minimum OCR word confidence of the value cell,
0 when a numeric warning applies), `unit`, `reference_interval`. **They are evidence, not probabilities.** OCR
engine confidences are not calibrated, and `calibrated: false` is stored with every record.

Two field lists are derived:

* `uncertain_fields` – highlighted ("Check") in the review UI;
* `required_fields` – a **mandatory check** ("Must check"): the report cannot be confirmed until the user corrects
  the field or explicitly marks it as matching the report (`verified_fields`, recorded as a revision).

Nothing is confirmed automatically. "Shown without a mandatory check" still means the user confirms the whole
report against the original.

## 2. Mandatory-check rules

| Rule | Applies to | Field |
|---|---|---|
| OCR word confidence of the value cell < 0.90 | OCR | value |
| OCR word confidence of any interval or unit word < 0.90 | OCR | reference_range / unit |
| Mean row word confidence < 0.80 | OCR | row |
| Association other than header columns, or a row issue | OCR (row issues also native) | row |
| Test name not confirmed by the catalogue | OCR | test |
| Confusable characters, possible magnitude error, negative value, engine disagreement, interval confusables, identity candidate, uncertain association, page-patient mismatch | all | the warning's field |
| Unrecognised unit, unusable interval, unexpected unit, ambiguous decimal, low extraction confidence | OCR only (text PDFs keep their existing rules) | the warning's field |
| Page quarantined (different patient name) | all | row |

Text-layer PDFs are never OCR'd; their established Phase 4–20 blocking rules are unchanged.

## 3. How the thresholds were set (tuning record)

Policy (`evaluation/ocr/FROZEN.json`): calibrate on dev, check on validation, run holdout once.

1. **Dev split.** The value-confidence floor 0.90 and row floor 0.80 were chosen on dev. With the first rule set,
   8 of 347 observations shown without a mandatory check were wrong (2.3%, 95% CI 1.2–4.5%); all 8 carried an
   unrecognised unit or unusable interval on an OCR page, which led to the OCR-only rule in row 7.
   A sweep of the value floor from 0.50 to 0.95 on the final dev run: OCR observations without any check fell
   from 16 to 13, and wrong ones from 1 to 0 at ≥ 0.80; 0.90 was kept.
2. **Validation split (first check).** 2 of 224 observations shown without a mandatory check were wrong (0.9%,
   CI 0.25–3.2%), one with no highlight at all:
   * a photographed interval "< 41" read as "<4" — the interval word had OCR confidence 0.49, but only the value
     cell's confidence was consulted;
   * a scanned value misread while the normalizer's `low_confidence` warning was only a soft highlight.

   **These were fixed using validation evidence** (range/unit word confidence floor; `low_confidence` mandatory on
   OCR). The validation split is therefore no longer an independent check of these two rules. After the change:
   dev 0 / 290 (CI 0–1.3%), validation 0 / 208 (CI 0–1.8%).
3. **Holdout.** Run once after the change; the result is reported in the benchmark without further changes.

## 4. What the measurements say (synthetic)

* On text-layer PDFs no observation was wrong; 277 of 336 (dev) were shown without a mandatory check.
* On OCR pages almost every observation gets a mandatory check: 831 of 844 on dev, 471 of 475 on validation. The
  OCR path pre-fills and points to the source; it does **not** remove the need to verify each value. This is a
  burden, and it is the intended trade-off for unverified OCR.
* Of all highlighted observations, 14.2% (dev) and 17.9% (validation) were actually wrong; the others were
  correct and only needed the user's confirmation.
* Errors that remain possible after these rules: a misread that the engine reports at high confidence with no
  structural warning on any field. The holdout figure is the best available estimate of that rate on synthetic
  documents; the real-world rate is unknown (W23).

## 5. Not done

* No probability calibration (Platt/isotonic): with ≈ 0 errors in the shown-without-check group there is nothing
  to calibrate against, and synthetic errors would not transfer to real documents.
* No per-laboratory or per-device thresholds.
