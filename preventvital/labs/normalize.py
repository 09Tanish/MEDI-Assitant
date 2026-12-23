"""
Normalisation and STRUCTURAL validation of extracted laboratory results.

What this module does:   map names to the catalogue, parse numbers, recognise
                         units, convert to the canonical unit with catalogue
                         factors, parse the printed range, transcribe the lab's
                         printed flag, and attach warnings.
What it never does:      decide whether a value is normal or abnormal, apply
                         physiological limits, or invent ranges. There are no
                         clinical thresholds anywhere in this module.

The confidence score is a transparent heuristic (documented below); it has not
been calibrated against real reports.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from .catalogue import Catalogue, Mapping, get_catalogue
from .numbers import NumberError, ParsedRange, parse_number, parse_range
from .schemas import NormalizedObservation, RawObservation, ReferenceRange, ReportMetadata

_FLAGS = {"H": "high", "HIGH": "high", "↑": "high", "L": "low", "LOW": "low", "↓": "low", "ABNORMAL": "abnormal",
          "*": "marked"}

# Warning codes (structural only). `blocking` ones must be fixed before confirmation.
WARNINGS = {
    "missing_test_name": ("The test name is missing.", True),
    "missing_value": ("No value was found.", True),
    "invalid_number": ("The value is not a valid number.", True),
    "ambiguous_decimal": ("The value uses a comma; check whether it is a decimal point.", False),
    "missing_unit": ("No unit was found.", False),
    "unrecognized_unit": ("The unit is not recognised.", False),
    "unit_not_expected_for_test": ("This unit is not one the catalogue expects for this test.", False),
    "invalid_reference_range": ("The printed reference range could not be read.", False),
    "missing_reference_range": ("No reference range was printed or found.", False),
    "unmapped_test": ("This name was not recognised as one of the supported tests. The result is kept as printed and is not used "
                      "for scoring. If it is a supported test, choose it with Correct.", False),
    "fuzzy_mapping": ("The test name was matched approximately; check it.", False),
    "conflicting_values": ("The same test appears with different values.", False),
    "duplicate_candidate": ("This result appears more than once.", False),
    "low_confidence": ("The extraction confidence is low; compare with the report.", False),
    # Phase 21 (docs/architecture/PHASE21_LAB_DOCUMENT_INTELLIGENCE.md)
    "identity_qualifier_blocked": ("The test name has a word (for example VLDL, non-HDL, urine, random, free or "
                                   "ratio) that makes it a different test from the closest catalogue test, so it was "
                                   "not matched.", False),
    "method_dependent_identity": ("This test depends on the method used (for example direct or calculated LDL). "
                                  "Check the method printed on the report.", False),
    "identity_candidate": ("The test name was matched approximately; check it.", False),
    "ocr_confusable_characters": ("The value contains characters that look like numbers (for example O and 0, "
                                  "l and 1). It was not changed: type the value exactly as printed.", True),
    "unreadable_number": ("The value could not be read as a number. Type it exactly as printed.", True),
    "negative_value": ("The value has a minus sign. Check it against the report.", False),
    "possible_magnitude_error": ("This value is far outside the laboratory's own printed interval and may be "
                                 "missing a decimal point. Check it against the report; it was not changed.", False),
    "qualitative_result": ("This is a text result (for example Nil or Positive). It is kept as printed and is not "
                           "used for scoring.", False),
    "engine_disagreement": ("Two text recognition engines read this value differently. Check it against the "
                            "report.", False),
    "table_association_uncertain": ("It was not certain which test this value belongs to. Check the row against the "
                                    "report.", False),
    "page_patient_mismatch": ("This result is on a page with a different patient name or report number from the "
                              "first page. Check that it belongs to you; it was set aside until you do.", True),
    "range_confusable_characters": ("The printed reference interval contains characters that may have been misread "
                                    "(for example S for 5 or a stray bracket). It was not changed.", False),
    "needs_verification": ("Part of this result could not be read reliably. Compare the highlighted area with the "
                           "report, then verify or correct each marked field before confirming.", True),
}
REPORT_WARNINGS = {
    "missing_sample_date": ("The sample collection date was not found. Enter it before confirming.", True),
    "sample_date_day_first_assumed": ("The date was read as day/month/year; check it.", False),
    "no_patient_name": ("No patient name was found on the report.", False),
    # Phase 9B. Non-blocking for now; whether it should block confirmation is a pending [CLINICAL] decision.
    "multiple_patient_names": ("Different patient names appear in this file. Check that every page and result "
                               "belongs to you before confirming.", False),
    # Phase 21 multi-page and image-quality findings (non-blocking; affected results carry their own warnings)
    "page_patient_mismatch": ("Some pages have a different patient name or report number. Results on those pages "
                              "were set aside for your review.", False),
    "multiple_report_ids": ("This file seems to contain more than one report.", False),
    "multiple_sample_dates": ("Pages in this file show different sample collection dates.", False),
    "duplicate_pages": ("A page appears more than once in this file.", False),
    "pages_missing": ("Page numbers suggest that some pages are missing from this file.", False),
    "pages_out_of_order": ("The pages are not in their printed order.", False),
    "image_blur": ("The photo looks blurred; values may be misread.", False),
    "image_low_resolution": ("The text in the image is very small; values may be misread.", False),
    "image_poor_lighting": ("The photo is dark; values may be misread.", False),
    "image_shadow": ("Part of the page is in shadow; values may be misread.", False),
    "image_glare": ("There is a reflection on the page; values may be misread.", False),
    "image_rotation": ("The page was turned automatically.", False),
    "image_perspective": ("The page was straightened automatically.", False),
    "image_cropped": ("Part of the page may be cut off.", False),
    "image_page_not_found": ("The edges of the page could not be found.", False),
    # Audit package 3 (AUD-03-001): nothing that could be a result is dropped without a sign
    "unread_lines": ("Some lines with numbers were not read. Compare each with the report: add the result, or mark that "
                     "it is not a result.", True),
    "picture_not_read": ("A page contains a picture, for example a logo, a graph or a table. Text inside pictures was "
                         "not read: check whether a result is in it.", False),
    "unread_lines_not_checked": ("This report was read before missed lines were checked for. Compare it with the "
                                 "original: a result may be missing.", False),
}


def _fmt(d: Decimal | None) -> str | None:
    if d is None:
        return None
    d = d.normalize()
    return format(d, "f")


def _convert(value: Decimal, factor, offset) -> Decimal:
    out = value * factor + offset
    return out.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if (factor != 1 or offset) else value


def _range_model(r: ParsedRange | None) -> ReferenceRange | None:
    if r is None:
        return None
    return ReferenceRange(text=r.text, low=_fmt(r.low), high=_fmt(r.high), low_inclusive=r.low_inclusive,
                          high_inclusive=r.high_inclusive)


@dataclass
class ObservationResult:
    raw: RawObservation
    normalized: NormalizedObservation
    warnings: list[str] = field(default_factory=list)
    confidence: float = 0.0


def normalize(raw: RawObservation, catalogue: Catalogue | None = None, *, test_override: str | None = None,
              low_confidence: float = 0.80) -> ObservationResult:
    cat = catalogue or get_catalogue()
    warnings: list[str] = []
    if test_override:
        test = cat.tests.get(test_override)
        mapping = Mapping(test, 1.0, "user") if test else Mapping(None, 0.0, "none")
    else:
        mapping = cat.lookup(raw.printed_name)
    ident = None
    if mapping.test is not None and mapping.method != "user":
        # Phase 21 (OCR-08): a qualifier printed in the name that the catalogue alias lacks (VLDL, non-HDL, urine,
        # random, free, D3, ratio ...) means a DIFFERENT test: refuse the mapping, keep the printed name.
        from .docintel.identity import classify as _classify_identity
        ident = _classify_identity(raw.printed_name, mapping)
        if ident["class"] == "unsupported":
            mapping = Mapping(None, 0.0, "none")
            warnings.append("identity_qualifier_blocked")
        elif ident["class"] == "method_dependent":
            warnings.append("method_dependent_identity")
    test = mapping.test
    if not raw.printed_name.strip():
        warnings.append("missing_test_name")
    if test is None:
        warnings.append("unmapped_test")
    elif mapping.method in ("fuzzy", "ocr_variant"):
        warnings.append("fuzzy_mapping")

    value = comparator = None
    ambiguous = False
    if not raw.value_text:
        warnings.append("missing_value")
    else:
        try:
            parsed = parse_number(raw.value_text)
            value, comparator, ambiguous = parsed.value, parsed.comparator, parsed.ambiguous_decimal
            if ambiguous:
                warnings.append("ambiguous_decimal")
        except NumberError:
            from .docintel.values import QUALITATIVE   # lazy: docintel imports this module
            # Phase 21: a printed text result (Nil, Negative, Trace, 2-4...) of a test outside the catalogue is kept
            # exactly as printed, never converted to a number and never scored. Every catalogue test is numeric, so
            # text where a catalogue test's number should be stays a blocking invalid_number (it may be a misread
            # or a value from the wrong column).
            qualitative = test is None and QUALITATIVE.match(" ".join(raw.value_text.split()))
            warnings.append("qualitative_result" if qualitative else "invalid_number")

    unit = cat.resolve_unit(raw.unit_text)
    if not raw.unit_text:
        warnings.append("missing_unit")
    elif unit is None:
        warnings.append("unrecognized_unit")
    elif test is not None and unit not in test.units:
        warnings.append("unit_not_expected_for_test")

    rng = None
    if raw.reference_range_text:
        try:
            rng = parse_range(raw.reference_range_text)
        except NumberError:
            warnings.append("invalid_reference_range")
    else:
        warnings.append("missing_reference_range")

    canonical_value = canonical_unit = canonical_range = basis = None
    if test is not None and unit is not None and unit in test.units:
        conv = test.units[unit]
        canonical_unit, basis = test.canonical_unit, conv.basis
        if value is not None:
            canonical_value = _fmt(_convert(value, conv.factor, conv.offset))
        if rng is not None:
            canonical_range = ReferenceRange(
                text=rng.text,
                low=_fmt(_convert(rng.low, conv.factor, conv.offset)) if rng.low is not None else None,
                high=_fmt(_convert(rng.high, conv.factor, conv.offset)) if rng.high is not None else None,
                low_inclusive=rng.low_inclusive, high_inclusive=rng.high_inclusive)

    normalized = NormalizedObservation(
        test_id=test.id if test else None, test_name=test.name if test else None, loinc=test.loinc if test else None,
        mapping_method=mapping.method, mapping_confidence=float(mapping.confidence),
        value=_fmt(value), comparator=comparator, unit=unit or (raw.unit_text or None),
        reference_range=_range_model(rng), printed_flag=_FLAGS.get((raw.flag_text or "").upper()),
        canonical_value=canonical_value, canonical_unit=canonical_unit, canonical_reference_range=canonical_range,
        conversion_basis=basis)

    # Confidence heuristic: start from the line's read confidence (OCR word confidence,
    # or 0.97 for a native PDF text layer), then discount for each structural doubt.
    conf = raw.line_confidence
    for code, factor in (("missing_value", 0.3), ("invalid_number", 0.3), ("missing_unit", 0.85),
                         ("unrecognized_unit", 0.85), ("invalid_reference_range", 0.9), ("ambiguous_decimal", 0.8),
                         ("fuzzy_mapping", 0.9)):
        if code in warnings:
            conf *= factor
    if test is not None and mapping.method != "user":
        conf *= max(mapping.confidence, 0.5) ** 0.5
    conf = round(conf, 3)
    if conf < low_confidence:
        warnings.append("low_confidence")
    return ObservationResult(raw, normalized, warnings, conf)


def cross_check(results: list[ObservationResult]) -> None:
    """Mark duplicates and conflicts between results of the same report (in place)."""
    groups: dict[str, list[ObservationResult]] = {}
    for r in results:
        key = r.normalized.test_id or ("unmapped:" + r.raw.printed_name.lower().strip())
        groups.setdefault(key, []).append(r)
    for items in groups.values():
        if len(items) < 2:
            continue
        values = {(i.normalized.canonical_value or i.normalized.value, i.normalized.unit) for i in items}
        if len(values) > 1:
            for i in items:
                i.warnings.append("conflicting_values")
        else:
            for i in items[1:]:
                i.warnings.append("duplicate_candidate")


def report_warnings(meta: ReportMetadata) -> list[str]:
    out = []
    if meta.sample_date is None:
        out.append("missing_sample_date")
    elif meta.sample_date_assumed_day_first:
        out.append("sample_date_day_first_assumed")
    if not meta.patient_name:
        out.append("no_patient_name")
    if meta.patient_names_differ:
        out.append("multiple_patient_names")
    return out


def blocking(codes: list[str]) -> list[str]:
    table = {**WARNINGS, **REPORT_WARNINGS}
    return [c for c in codes if table.get(c, ("", False))[1]]
