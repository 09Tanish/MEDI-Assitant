"""Evidence-cited analyte-specific conversions (Phase 20B, DQ-03 / W14).

`units.py` converts only within one physical dimension. Converting a mass concentration (mg/dL) to a substance
concentration (mmol/L) needs the analyte's molar mass, which this module takes from `analyte_conversions.json`:

  * PERFORMED only for entries with status `evidence_cited`: one defined molecule, a molar mass cited from ChEBI and
    re-derived from its formula with IUPAC standard atomic weights (the loader refuses an entry whose two values
    disagree beyond the registry tolerance).
  * Conventions (triglycerides as triolein, 25-OH vitamin D as calcidiol, B12 as cyanocobalamin) and the HbA1c
    NGSP/IFCC regression are cited but NOT performed [CLINICAL].
  * Exact rational arithmetic; displayed value rounded by dq-round-1; the unrounded value is kept.
  * The output is a data-quality transformation with its evidence. It never replaces the reported value and the
    registry carries `clinical_use: not_approved`: risk, scoring and interpretation engines do not call this module.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

from . import units as U

PATH = Path(__file__).with_name("analyte_conversions.json")
TRANSFORMATION_ID = "dq.analyte_conversion"
PERFORMED = "analyte_converted"
NOT_PERFORMED = "analyte_conversion_not_performed"
NO_ENTRY = "no_cited_conversion"
_FORMULA = re.compile(r"([A-Z][a-z]?)(\d*)")
_MASS_DIM, _SUBST_DIM = "mass_concentration", "substance_concentration"


class AnalyteRegistryError(ValueError):
    pass


def formula_mass(formula: str, weights: dict[str, str]) -> Decimal:
    """Molar mass from a molecular formula (e.g. C27H46O) and atomic weights. Refuses unknown elements."""
    if not formula or "".join(f"{e}{n}" for e, n in _FORMULA.findall(formula)) != formula:
        raise AnalyteRegistryError(f"unreadable formula {formula!r}")
    total = Decimal(0)
    for el, n in _FORMULA.findall(formula):
        if el not in weights:
            raise AnalyteRegistryError(f"no atomic weight for {el!r} in {formula!r}")
        total += Decimal(weights[el]) * (int(n) if n else 1)
    return total


def validate(data: dict) -> dict:
    weights = data["atomic_weights"]["values"]
    tol = Decimal(data["agreement_tolerance_g_per_mol"])
    reg = U.get_registry()
    seen: set[str] = set()
    if data.get("clinical_use") != "not_approved" and not (data.get("approval") or {}).get("approver"):
        raise AnalyteRegistryError("clinical use needs a named approver")
    for e in data["entries"]:
        for t in e["test_ids"]:
            if t in seen:
                raise AnalyteRegistryError(f"{t}: more than one entry")
            seen.add(t)
        if e["status"] != "evidence_cited":
            continue
        ev = e.get("evidence") or {}
        for k in ("chebi_id", "formula", "molar_mass_g_per_mol", "url", "sha256", "retrieved"):
            if not ev.get(k):
                raise AnalyteRegistryError(f"{e['test_ids']}: evidence_cited needs {k}")
        derived = formula_mass(ev["formula"], weights)
        if abs(derived - Decimal(ev["molar_mass_g_per_mol"])) > tol:
            raise AnalyteRegistryError(f"{e['test_ids']}: cited {ev['molar_mass_g_per_mol']} != formula {derived}")
        mu, su = reg.resolve(e["mass_unit"]), reg.resolve(e["substance_unit"])
        if not mu or mu.dimension != _MASS_DIM or not su or su.dimension != _SUBST_DIM:
            raise AnalyteRegistryError(f"{e['test_ids']}: units must be a mass and a substance concentration")
    return data


@lru_cache(maxsize=1)
def registry() -> dict:
    return validate(json.loads(PATH.read_text(encoding="utf-8")))


def entry(test_id: str | None) -> dict | None:
    for e in registry()["entries"]:
        if test_id in e["test_ids"]:
            return e
    return None


@dataclass(frozen=True)
class AnalyteConversion:
    status: str
    test_id: str | None
    from_unit: str | None
    to_unit: str | None
    original_value: str | None
    value: str | None = None
    unrounded: str | None = None
    molar_mass: str | None = None
    reason: str | None = None
    evidence: dict | None = None

    def transformation(self) -> dict:
        r = registry()
        return {"transformation_id": TRANSFORMATION_ID, "version": r["version"], "method": "molar_mass",
                "status": self.status, "test_id": self.test_id,
                "original": {"value": self.original_value, "unit": self.from_unit},
                "result": {"value": self.value, "unit": self.to_unit, "unrounded": self.unrounded},
                "molar_mass_g_per_mol": self.molar_mass, "rounding": r["rounding"],
                "clinical_use": r["clinical_use"], "evidence": self.evidence, "reason": self.reason}


def convert(test_id: str | None, value, from_text: str | None, to_text: str | None) -> AnalyteConversion:
    """Convert between a mass and a substance concentration for one catalogue test, or say why not."""
    reg = U.get_registry()
    a, b = reg.resolve(from_text), reg.resolve(to_text)
    original = None if value is None else str(value)
    fu, tu = (a.code if a else from_text), (b.code if b else to_text)
    e = entry(test_id)
    if e is None:
        return AnalyteConversion(NO_ENTRY, test_id, fu, tu, original, reason="no cited conversion for this test")
    if e["status"] != "evidence_cited":
        return AnalyteConversion(NOT_PERFORMED, test_id, fu, tu, original, reason=e["note"], evidence=e["evidence"])
    if not a or not b or {a.dimension, b.dimension} != {_MASS_DIM, _SUBST_DIM}:
        return AnalyteConversion(NOT_PERFORMED, test_id, fu, tu, original,
                                 reason="needs one mass and one substance concentration unit from the registry")
    d = U.parse_decimal(value)
    if d is None:
        return AnalyteConversion(U.INVALID_VALUE, test_id, fu, tu, original, reason="value is not a finite decimal")
    m = Fraction(Decimal(e["evidence"]["molar_mass_g_per_mol"]))
    base = Fraction(d) * a.to_base                      # g/L or mol/L
    res = (base / m if a.dimension == _MASS_DIM else base * m) / b.to_base
    unrounded, _ = U._frac_to_decimal(res)
    shown = unrounded
    if unrounded != 0:
        exp = unrounded.adjusted() - (U._sig_digits(d) + 1) + 1
        shown = unrounded.quantize(Decimal(1).scaleb(exp), rounding=ROUND_HALF_EVEN)
    return AnalyteConversion(PERFORMED, test_id, a.code, b.code, original, value=U._fixed(shown),
                             unrounded=U._plain(unrounded), molar_mass=e["evidence"]["molar_mass_g_per_mol"],
                             evidence={k: e["evidence"][k] for k in ("chebi_id", "url", "sha256", "retrieved")})


def consistent_within_reported_precision(test_id: str | None, a_value, a_unit, b_value, b_unit) -> dict:
    """Could two printed results be the same measurement reported in different units?

    Converts each into the other's unit and rounds to the other value's printed decimal places (ROUND_HALF_EVEN).
    `consistent` when either direction reproduces the other printed value exactly. Only a hint for review."""
    out = {"status": NO_ENTRY, "consistent": None, "checks": []}
    for (v1, u1), (v2, u2) in (((a_value, a_unit), (b_value, b_unit)), ((b_value, b_unit), (a_value, a_unit))):
        c = convert(test_id, v1, u1, u2)
        out["status"] = c.status
        if c.status != PERFORMED:
            return out
        target = U.parse_decimal(v2)
        if target is None:
            return {"status": U.INVALID_VALUE, "consistent": None, "checks": []}
        q = Decimal(c.unrounded).quantize(Decimal(1).scaleb(target.as_tuple().exponent), rounding=ROUND_HALF_EVEN)
        out["checks"].append({"from": f"{v1} {c.from_unit}", "converted": str(q), "printed": str(v2),
                              "match": q == target})
    out["consistent"] = any(c["match"] for c in out["checks"])
    return out
