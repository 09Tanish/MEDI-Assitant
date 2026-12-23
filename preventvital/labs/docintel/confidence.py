"""
Field-level extraction confidence and abstention (OCR-12).

Six separate components are recorded for every observation. They are evidence for the reviewer, not probabilities:
an OCR engine's word confidence is not a calibrated probability that a medical value is correct. The abstention
rule below was set on the dev split of the frozen benchmark and checked on the validation split; the measured error
rates of accepted and abstained observations are reported in docs/evaluation/PHASE21_OCR_BENCHMARK.md.

Whatever the confidence, every observation still requires the patient's confirmation: "accepted" here only means
"not specially highlighted"; nothing is confirmed automatically.
"""
from __future__ import annotations

CONFIDENCE_VERSION = "labs-confidence-1.1.0"
# Abstention threshold on the minimum OCR word confidence of the value cell (dev split; see module docstring).
OCR_VALUE_MIN_CONF = 0.90
OCR_ROW_MIN_CONF = 0.80
# Phase 21B: the thresholds above were calibrated on Tesseract word confidences only. Another engine's scores have a
# different distribution (dev subset, docs/research/OCR_TECHNOLOGY_COMPARISON.md section 5: PaddleOCR with the
# binarised profile showed one wrong observation with no mandatory check). For any engine not listed here, every
# numeric field read by OCR is a mandatory check, whatever the engine reports.
CALIBRATED_ENGINES = ("tesseract", "tesseract_psm4")

# Warnings from labs.normalize that make a field uncertain
FIELD_OF_WARNING = {
    "invalid_number": "value", "missing_value": "value", "ambiguous_decimal": "value", "low_confidence": "value",
    "ocr_confusable_characters": "value", "possible_magnitude_error": "value", "negative_value": "value",
    "engine_disagreement": "value", "missing_unit": "unit", "unrecognized_unit": "unit",
    "unit_not_expected_for_test": "unit", "invalid_reference_range": "reference_range",
    "fuzzy_mapping": "test", "identity_candidate": "test", "method_dependent_identity": "test",
    "table_association_uncertain": "row", "page_patient_mismatch": "row", "conflicting_values": "value",
    "duplicate_candidate": "row", "range_confusable_characters": "reference_range",
}
# An interval that was printed but could not be read is a mandatory check on every page type (W27, Phase 25). No stratum
# (trimester, age, sex) is ever chosen, and no interval is stored.
ALWAYS_REQUIRED_WARNINGS = ("invalid_reference_range",)
# Normalisation findings that become mandatory checks on OCR pages only (text layers keep their existing rules)
OCR_REQUIRED_WARNINGS = ("unrecognized_unit", "invalid_reference_range", "unit_not_expected_for_test",
                         "ambiguous_decimal", "low_confidence")
# Extraction-time findings (labs.normalize cannot recompute them): their fields must be verified or corrected.
REQUIRED_WARNINGS = ("ocr_confusable_characters", "possible_magnitude_error", "negative_value", "engine_disagreement",
                     "table_association_uncertain", "page_patient_mismatch", "range_confusable_characters",
                     "identity_candidate")


def assess(*, native: bool, value_words_conf: list[float], row_words_conf: list[float], identity: dict,
           warnings: list[str], association: str, row_issues: list[str], unit_ok: bool, range_info: dict,
           range_words_conf: list[float] = (), unit_words_conf: list[float] = (),
           engine: str = "tesseract_psm4") -> dict:
    text_c = 1.0 if native else (sum(row_words_conf) / len(row_words_conf) if row_words_conf else 0.0)
    value_c = 1.0 if native else (min(value_words_conf) if value_words_conf else 0.0)
    comp = {
        "text_recognition": round(text_c, 3),
        "table_association": 0.95 if association == "header_columns" and not row_issues else
        (0.7 if association == "line_pattern" else 0.4),
        "identity": {"exact": 1.0, "candidate": 0.6, "method_dependent": 0.5, "ambiguous": 0.3,
                     "unsupported": 0.0}[identity["class"]],
        "numeric": round(value_c, 3) if not ({"invalid_number", "missing_value", "ocr_confusable_characters",
                                              "possible_magnitude_error"} & set(warnings)) else 0.0,
        "unit": 1.0 if unit_ok else (0.0 if "missing_unit" in warnings else 0.4),
        "reference_interval": 1.0 if range_info.get("usable_for_comparison") else
        (0.5 if range_info.get("structure") in ("stratified", "categorical", "qualitative") else 0.0),
    }
    uncertain = sorted({FIELD_OF_WARNING[w] for w in warnings if w in FIELD_OF_WARNING})
    # `required`: uncertainty that only the extraction knows about (how well the image was read, how the row was
    # put together). The user must correct or explicitly verify these fields before confirming (blocking
    # `needs_verification`). Findings that normalisation already recomputes from the text (an ambiguous decimal, a
    # missing unit, a method-dependent identity...) keep their existing blocking or non-blocking status and are only
    # highlighted here, so the established review rules do not change for text PDFs, except for an unreadable interval.
    required = {FIELD_OF_WARNING[w] for w in warnings if w in REQUIRED_WARNINGS or w in ALWAYS_REQUIRED_WARNINGS}
    if not native:
        # On an OCR page an unrecognised unit or unreadable interval is usually a misread, not an unusual printed
        # unit. Dev split (tesseract_psm4, otsu profiles): all 8 wrong OCR observations that had no mandatory check
        # carried one of these warnings; with this rule none remained (docs/data/EXTRACTION_CONFIDENCE.md).
        required |= {FIELD_OF_WARNING[w] for w in warnings if w in OCR_REQUIRED_WARNINGS}
    if not native and engine not in CALIBRATED_ENGINES:
        required |= {"value", "unit", "reference_range"}
    if not native and value_words_conf and min(value_words_conf) < OCR_VALUE_MIN_CONF:
        required.add("value")
    # The same word-confidence floor applies to the other numeric cells. Validation split (diagnosis recorded in
    # docs/data/EXTRACTION_CONFIDENCE.md): "< 41" read as "<4" at word confidence 0.49 was shown with no check,
    # because only the value cell's confidence was consulted.
    if not native and range_words_conf and min(range_words_conf) < OCR_VALUE_MIN_CONF:
        required.add("reference_range")
    if not native and unit_words_conf and min(unit_words_conf) < OCR_VALUE_MIN_CONF:
        required.add("unit")
    if not native and text_c < OCR_ROW_MIN_CONF:
        required.add("row")
    if association != "header_columns" or row_issues:
        uncertain.append("row")
        if not native or row_issues:
            required.add("row")
    if identity["class"] in ("candidate", "method_dependent", "ambiguous"):
        uncertain.append("test")
    if not native and identity["class"] == "unsupported":
        # an OCR'd name that no catalogue entry confirms has nothing checking its spelling (dev split: method text
        # glued onto names in cropped photos); the user confirms the name against the source
        required.add("test")
    uncertain = sorted(set(uncertain) | required)
    return {"version": CONFIDENCE_VERSION, "components": comp, "uncertain_fields": uncertain,
            "required_fields": sorted(required), "needs_review": bool(uncertain), "calibrated": False,
            "thresholds_calibrated_for_engine": native or engine in CALIBRATED_ENGINES}
