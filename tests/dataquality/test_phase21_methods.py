"""Phase 21 -> Phase 20 (OCR-11, OCR-15, W15): printed method/specimen/fasting reach compatibility; unknown stays
unknown."""
from __future__ import annotations

from types import SimpleNamespace as NS

from preventvital.dataquality import compatibility as C
from preventvital.dataquality import model as M


def _ev(method=None, specimen=None):
    return {"method": {"text": method, "source": "extracted"} if method else {"text": None, "source": "not_printed"},
            "specimen": {"text": specimen, "source": "extracted_from_name"} if specimen else
            {"text": None, "source": "not_printed"}}


def test_printed_method_is_recorded_as_unverified_extraction():
    m = M.lab_method(NS(evidence=_ev("Hexokinase", "Plasma")), NS(analysis={"fasting": {"text": "Fasting",
                                                                                           "source": "extracted"}}))
    assert m["assay"] == "Hexokinase" and m["specimen"] == "Plasma" and m["fasting_status"] == "Fasting"
    assert m["status"] == "recorded" and m["source"] == "extracted_from_report_unverified"


def test_nothing_printed_stays_not_recorded():
    m = M.lab_method(NS(evidence=_ev()), NS(analysis=None))
    assert m["status"] == "not_recorded" and m["assay"] is None and m["source"] is None
    m = M.lab_method(NS(evidence=None), NS(analysis=None))          # legacy extraction: no evidence at all
    assert m["status"] == "not_recorded"


def test_different_printed_methods_are_not_compared():
    a = M.lab_method(NS(evidence=_ev("Hexokinase")), NS(analysis=None))
    b = M.lab_method(NS(evidence=_ev("GOD-POD")), NS(analysis=None))
    assert M.method_compatible(a, b)["status"] == "method_incompatible"
    unknown = M.lab_method(NS(evidence=_ev()), NS(analysis=None))
    assert M.method_compatible(a, unknown)["status"] == "compatible"           # unknown is not assumed different
    assert M.method_compatible(a, unknown, required=("assay",))["status"] == "method_unknown"
    _ = C
