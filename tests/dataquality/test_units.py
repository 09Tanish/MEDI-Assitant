"""DQ-03: unit registry and conversion regression tests. Synthetic values only; no clinical meaning."""
from __future__ import annotations

import json
from decimal import Decimal

import pytest

from preventvital.dataquality import readiness
from preventvital.labs.catalogue import get_catalogue
from preventvital.measures import units as U

# (value, from, to, expected display value, expected unrounded, exact)
EXACT = [
    ("5.5", "g/dL", "g/L", "55", "55", True),
    ("55", "g/L", "g/dL", "5.5", "5.5", True),
    ("13.20", "g/dL", "g/L", "132.0", "132.0", True),          # significant zero kept
    ("1.234", "mg/dL", "g/L", "0.01234", "0.01234", True),
    ("250", "mg/L", "mg/dL", "25.0", "25.0", True),
    ("2.50", "µIU/mL", "mIU/L", "2.50", "2.50", True),         # u[IU]/mL = m[IU]/L exactly
    ("2.50", "uIU/ml", "miu/l", "2.50", "2.50", True),          # spelling variants
    ("4.1", "mIU/L", "µIU/mL", "4.1", "4.1", True),
    ("0.5", "µkat/L", "U/L", "30", "30", True),                # 1 ukat/L = 60 U/L (UCUM: U = umol/min)
    ("30", "U/L", "µkat/L", "0.500", "0.5", True),
    ("45", "U/L", "µkat/L", "0.750", "0.75", True),
    ("7.2", "10^3/µL", "/cumm", "7200", "7200", True),
    ("7.2", "10^3/µL", "10^9/L", "7.2", "7.2", True),
    ("4.5", "10^6/µL", "10^12/L", "4.5", "4.5", True),
    ("120", "lb", "kg", "54.43", "54.4310844", True),
    ("70", "kg", "g", "70000", "70000", True),
    ("170", "cm", "m", "1.70", "1.70", True),
    ("65", "in", "cm", "165", "165.1", True),                   # 2 significant digits + 1
    ("65.0", "in", "cm", "165.1", "165.1", True),
    ("6", "ft", "in", "72", "72", False),                       # 12 exactly -> sig 1 + 1 = 2 digits
    ("98.6", "°F", "°C", "37.00", "37", True),
    ("37.0", "°C", "°F", "98.60", "98.6", True),
    ("1000", "ng/mL", "µg/L", "1000", "1000", True),
    ("25", "nmol/L", "pmol/L", "25000", "25000", True),
]


@pytest.mark.parametrize("value,src,dst,shown,unrounded,exact", EXACT)
def test_exact_conversions(value, src, dst, shown, unrounded, exact):
    c = U.convert(value, src, dst)
    assert c.status in (U.CONVERTED, U.IDENTICAL), c
    assert c.value == shown
    assert Decimal(c.unrounded) == Decimal(unrounded)
    t = c.transformation()
    assert t["original"] == {"value": value, "unit": U.get_registry().resolve(src).code}
    assert t["evidence"]["ucum_version"] == "2.3" and t["evidence"]["registry_version"]


def test_round_trip_is_exact_for_power_of_ten():
    for v in ("0.001", "5.5", "123.456", "0"):
        there = U.convert(v, "mg/dL", "g/L")
        back = U.convert(there.value, "g/L", "mg/dL")
        assert Decimal(back.value) == Decimal(v)


@pytest.mark.parametrize("src,dst", [
    ("mg/dL", "mmol/L"), ("mmol/L", "mg/dL"), ("µmol/L", "mg/dL"), ("ng/mL", "nmol/L"), ("pg/mL", "pmol/L"),
    ("%", "mmol/mol"), ("mmol/mol", "%"), ("mEq/L", "mmol/L"), ("g/dL", "mmol/L"), ("U/L", "mg/dL"),
])
def test_analyte_specific_conversions_are_never_performed(src, dst):
    c = U.convert("100", src, dst)
    assert c.status == U.ANALYTE_SPECIFIC and c.value is None and c.unrounded is None


@pytest.mark.parametrize("src,dst,status", [
    ("IU/L", "U/L", U.ARBITRARY), ("U/L", "IU/L", U.ARBITRARY), ("µIU/mL", "ng/mL", U.ARBITRARY),
    ("kg", "mmHg", U.INCOMPATIBLE), ("cm", "kg", U.INCOMPATIBLE), ("fL", "pg", U.INCOMPATIBLE),
    ("mg/dL", "kg", U.INCOMPATIBLE), ("furlongs", "m", U.UNSUPPORTED_UNIT), ("F", "C", U.UNSUPPORTED_UNIT),
    (None, "kg", U.MISSING_UNIT), ("", "kg", U.MISSING_UNIT), ("kg", "  ", U.MISSING_UNIT),
])
def test_refusals(src, dst, status):
    c = U.convert("1", src, dst)
    assert c.status == status and c.value is None


@pytest.mark.parametrize("value", [1.5, "abc", "NaN", "Infinity", None, True, "1e400000"])
def test_invalid_values_are_refused_not_coerced(value):
    c = U.convert(value, "kg", "g")
    assert c.status in (U.INVALID_VALUE, U.CONVERTED)
    if value in (1.5, "abc", "NaN", "Infinity", None, True):
        assert c.status == U.INVALID_VALUE   # floats are refused: only printed decimal text is converted


def test_registry_integrity():
    reg = U.get_registry()
    data = json.loads(U.REGISTRY_PATH.read_text(encoding="utf-8"))
    assert data["version"] == reg.version and data["ucum_source"]["sha256"]
    for code, unit in reg.units.items():
        assert unit.dimension in reg.dimensions, code
        assert unit.affine or unit.to_base > 0
    # every unit the lab catalogue recognises is in the registry (so no lab unit is silently unsupported)
    for canonical in get_catalogue()._unit_index.values():
        assert reg.resolve(canonical) is not None, canonical


def test_never_equivalent_pairs_are_not_convertible():
    for pair in U.get_registry().never_equivalent:
        a, b = pair["units"]
        assert U.convert("1", a, b).status not in (U.CONVERTED, U.IDENTICAL)


def test_analyte_status_shows_catalogue_factor_only_as_unverified_reference():
    st = readiness.analyte_conversion_status("glucose_fasting", "mmol/L", "mg/dL")
    assert st["available_for_clinical_use"] is False and st["status"] == U.ANALYTE_SPECIFIC
    assert st["catalogue_reference"]["catalogue_review_status"] != "APPROVED"


def test_registry_ratios_match_the_ucum_definitions_recorded_in_the_verifier():
    """tools/verify_unit_registry.py checks these definitions against ucum-essence.xml (not redistributed); this
    test keeps the registry consistent with them in CI, where the essence file is absent."""
    import importlib.util
    from fractions import Fraction
    from pathlib import Path
    path = Path(__file__).resolve().parents[2] / "tools" / "verify_unit_registry.py"
    spec = importlib.util.spec_from_file_location("verify_unit_registry", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    reg = U.get_registry()
    for a, b, expected in mod.EXPECTED:
        assert reg.units[a].to_base / reg.units[b].to_base == expected, (a, b)
    assert reg.units["lb"].to_base / reg.units["kg"].to_base == Fraction("0.45359237")
