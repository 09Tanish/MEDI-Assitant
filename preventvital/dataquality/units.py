"""Versioned unit registry and deterministic unit conversion (DQ-03).

Rules:
  * Decimal / exact rational arithmetic only; never float.
  * A conversion is performed only between units of the same registry dimension, using factors derived from the
    UCUM definitions recorded in unit_registry.json (prefixes, U = umol/min, [lb_av], [in_i], degF).
  * Units of different dimensions are never converted, even when UCUM would call them commensurable (for example
    % and mmol/mol, both dimensionless). Analyte-specific conversions (mg/dL <-> mmol/L, HbA1c NGSP <-> IFCC,
    mEq/L <-> mmol/L) are reported as `requires_clinical_verification` and are NOT performed [CLINICAL].
  * Arbitrary units ([IU]) convert only by prefix within [IU].
  * A unit that is not in the registry is `unsupported`; nothing is inferred from a missing unit.
  * Rounding policy `dq-round-1` (see the registry): power-of-ten factors are exact; other exact factors keep the
    unrounded value and display input significant digits + 1, ROUND_HALF_EVEN.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation, localcontext
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

REGISTRY_PATH = Path(__file__).with_name("unit_registry.json")
TRANSFORMATION_ID = "dq.unit_conversion"

# Results
CONVERTED = "converted"
IDENTICAL = "identical"
UNSUPPORTED_UNIT = "unsupported_unit"
MISSING_UNIT = "missing_unit"
INCOMPATIBLE = "incompatible_dimension"
ANALYTE_SPECIFIC = "requires_clinical_verification"
ARBITRARY = "arbitrary_unit_not_convertible"
INVALID_VALUE = "invalid_value"


def unit_key(text: str) -> str:
    t = text.strip().lower().replace("µ", "u").replace("μ", "u").replace(" ", "")
    return t.rstrip(".")


@dataclass(frozen=True)
class Unit:
    code: str          # registry display code, e.g. "mg/dL"
    ucum: str
    dimension: str
    to_base: Fraction | None   # None for affine units
    derivation: str
    affine: bool = False


class UnitRegistry:
    def __init__(self, data: dict) -> None:
        self.version = data["version"]
        self.registry_id = data["registry_id"]
        self.ucum_source = data["ucum_source"]
        self.rounding_policy = data["rounding_policy"]
        self.dimensions = data["dimensions"]
        self.never_equivalent = data["never_equivalent"]
        self.units: dict[str, Unit] = {}
        for code, u in data["units"].items():
            affine = u["to_base"].startswith("affine")
            self.units[code] = Unit(code, u["ucum"], u["dimension"], None if affine else Fraction(u["to_base"]),
                                    u["derivation"], affine)
        self._index = {unit_key(k): v for k, v in data["aliases"].items()}
        for code in self.units:
            self._index.setdefault(unit_key(code), code)
        for code, u in self.units.items():          # the official UCUM code also resolves ([lb_av], mm[Hg], Cel)
            prior = self._index.setdefault(unit_key(u.ucum), code)
            if prior != code:
                raise ValueError(f"UCUM code {u.ucum!r} of {code!r} already means {prior!r}")
        bad = [a for a, c in data["aliases"].items() if c not in self.units]
        if bad:
            raise ValueError(f"aliases point at unknown units: {bad}")

    def resolve(self, text: str | None) -> Unit | None:
        if not text or not text.strip():
            return None
        code = self._index.get(unit_key(text))
        return self.units.get(code) if code else None

    def describe(self) -> dict:
        return {"registry_id": self.registry_id, "version": self.version, "ucum_source": self.ucum_source,
                "rounding_policy": self.rounding_policy,
                "units": {c: {"ucum": u.ucum, "dimension": u.dimension, "derivation": u.derivation}
                          for c, u in self.units.items()},
                "never_equivalent": self.never_equivalent}


@lru_cache(maxsize=1)
def get_registry() -> UnitRegistry:
    return UnitRegistry(json.loads(REGISTRY_PATH.read_text(encoding="utf-8")))


def _sig_digits(d: Decimal) -> int:
    t = d.as_tuple()
    digits = list(t.digits)
    while len(digits) > 1 and digits[0] == 0:
        digits.pop(0)
    return max(len(digits), 1)


def _is_power_of_ten(f: Fraction) -> bool:
    for x in (f.numerator, f.denominator):
        while x % 10 == 0 and x > 1:
            x //= 10
        if x != 1:
            return False
    return True


def _frac_to_decimal(f: Fraction, prec: int = 28) -> tuple[Decimal, bool]:
    """Decimal of f, and whether it is exact (terminating within `prec` digits)."""
    with localcontext() as ctx:
        ctx.prec = prec
        d = Decimal(f.numerator) / Decimal(f.denominator)
    return d, Fraction(d) == f


def _plain(d: Decimal) -> str:
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".") if "E" not in s else s
    return s if s not in ("-0", "") else "0"


def _fixed(d: Decimal) -> str:
    """Fixed-point text that keeps significant trailing zeros ("2.50" stays "2.50")."""
    if d == 0 and d.as_tuple().exponent > 0:
        return "0"
    return format(d, "f")


def parse_decimal(value) -> Decimal | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, float):
        return None  # floats are refused: the registry works on the printed decimal text
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


@dataclass(frozen=True)
class Conversion:
    status: str
    from_unit: str | None
    to_unit: str | None
    original_value: str | None
    value: str | None = None            # displayed value (rounding policy applied)
    unrounded: str | None = None        # exact or 28-digit value
    exact: bool = False
    factor: str | None = None
    rounding: str | None = None
    reason: str | None = None

    def transformation(self) -> dict:
        """Transformation record (DQ-02): id, version, method, original, result, evidence."""
        reg = get_registry()
        return {"transformation_id": TRANSFORMATION_ID, "version": reg.version, "method": "ucum_dimension_factor",
                "status": self.status, "original": {"value": self.original_value, "unit": self.from_unit},
                "result": {"value": self.value, "unit": self.to_unit, "unrounded": self.unrounded},
                "exact": self.exact, "factor": self.factor, "rounding": self.rounding,
                "evidence": {"registry": reg.registry_id, "registry_version": reg.version,
                             "ucum_version": reg.ucum_source["ucum_version"],
                             "ucum_sha256": reg.ucum_source["sha256"]},
                "reason": self.reason}


def classify_pair(from_text: str | None, to_text: str | None) -> tuple[str, Unit | None, Unit | None]:
    reg = get_registry()
    if not from_text or not to_text or not from_text.strip() or not to_text.strip():
        return MISSING_UNIT, None, None
    a, b = reg.resolve(from_text), reg.resolve(to_text)
    if a is None or b is None:
        return UNSUPPORTED_UNIT, a, b
    if a.code == b.code:
        return IDENTICAL, a, b
    if a.dimension != b.dimension:
        if "arbitrary_iu_concentration" in (a.dimension, b.dimension):
            return ARBITRARY, a, b
        if {a.dimension, b.dimension} <= {"mass_concentration", "substance_concentration",
                                          "equivalent_concentration", "percent_fraction", "substance_fraction",
                                          "catalytic_concentration", "arbitrary_iu_concentration"}:
            return ANALYTE_SPECIFIC, a, b
        return INCOMPATIBLE, a, b
    return CONVERTED, a, b


def convert(value, from_text: str | None, to_text: str | None) -> Conversion:
    """Convert a printed decimal value between two registry units, or say exactly why not."""
    status, a, b = classify_pair(from_text, to_text)
    original = None if value is None else str(value)
    fu, tu = (a.code if a else from_text), (b.code if b else to_text)
    d = parse_decimal(value)
    if d is None:
        return Conversion(INVALID_VALUE, fu, tu, original, reason="value is not a finite decimal number")
    if status == IDENTICAL:
        return Conversion(IDENTICAL, fu, tu, original, value=_fixed(d), unrounded=_fixed(d), exact=True, factor="1")
    if status != CONVERTED:
        reasons = {MISSING_UNIT: "a unit is missing; no unit is inferred",
                   UNSUPPORTED_UNIT: "unit not in the registry",
                   INCOMPATIBLE: "different physical dimensions",
                   ARBITRARY: "[IU] is an arbitrary unit; it converts only by prefix within [IU]",
                   ANALYTE_SPECIFIC: "conversion depends on the analyte or assay and has not been verified by a "
                                     "clinical biochemist [CLINICAL]"}
        return Conversion(status, fu, tu, original, reason=reasons[status])
    if a.affine or b.affine:
        exact_f = Fraction(d)
        if a.code == "°F":
            res = (exact_f - 32) * Fraction(5, 9)
        else:
            res = exact_f * Fraction(9, 5) + 32
        factor = "affine: Cel = (degF - 32) x 5/9"
    else:
        f = a.to_base / b.to_base
        res = Fraction(d) * f
        factor_d, factor_exact = _frac_to_decimal(f)
        factor = _plain(factor_d) if factor_exact else f"{f.numerator}/{f.denominator}"
        if _is_power_of_ten(f):
            k = len(str(f.numerator)) - len(str(f.denominator))
            out = d.scaleb(k)  # moves the decimal point only: the printed significant digits are kept
            return Conversion(CONVERTED, a.code, b.code, original, value=_fixed(out), unrounded=_fixed(out),
                              exact=True, factor=factor, rounding="none_power_of_ten")
    unrounded, exact = _frac_to_decimal(res)
    sig = _sig_digits(d) + 1
    shown = unrounded
    if unrounded != 0:
        exp = unrounded.adjusted() - sig + 1
        shown = unrounded.quantize(Decimal(1).scaleb(exp), rounding=ROUND_HALF_EVEN)
    return Conversion(CONVERTED, a.code, b.code, original, value=_fixed(shown), unrounded=_plain(unrounded),
                      exact=exact, factor=factor, rounding="dq-round-1:significant_digits_plus_one:ROUND_HALF_EVEN")


def analyte_conversion_status(test_id: str | None, from_text: str | None, to_text: str | None) -> dict:
    """Status of an analyte-specific conversion. The catalogue's factors are shown as unverified references only;
    they are never applied by this module."""
    from ..labs.catalogue import get_catalogue
    cat = get_catalogue()
    test = cat.tests.get(test_id or "")
    ref = None
    if test:
        a, b = cat.resolve_unit(from_text), cat.resolve_unit(to_text)
        conv = test.units.get(a) if b == test.canonical_unit else None
        if conv is not None:
            ref = {"factor": str(conv.factor), "offset": str(conv.offset), "basis": conv.basis,
                   "catalogue_version": cat.version, "catalogue_review_status": cat.review.get("status")}
    return {"status": ANALYTE_SPECIFIC, "available_for_clinical_use": False, "catalogue_reference": ref,
            "required_approval": "clinical biochemist verification of factor, assay and rounding [CLINICAL]"}
