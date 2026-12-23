"""Widest accepted value of every measured input of the cardiovascular models (AUD-04-002).

One table for all models. A value outside it is refused, never clamped or converted: the usual cause is a wrong unit
(5.5 typed for a cholesterol in mg/dL). These are entry limits for the equations, not normal ranges and not clinical
thresholds. [CLINICAL] A clinician must review them before any model is approved for personal use.

A range cannot find every unit error: 2.1 g/L cholesterol is also a possible value in mmol/L. The unit label check
before the equations (`assessment._lab`) is the first barrier, this table the second.
"""
from __future__ import annotations

import math

from ..dataquality.constants import factor

GLOBORISK = "Globorisk package, plausible range of its input check"
ENGINEERING = "PreventVital entry limit, chosen to exclude other units; not from a clinical source [CLINICAL]"
_TC = (1.75, 20.0)            # mmol/L
_MG = float(factor("cholesterol_total", "mmol/L", "mg/dL", "molar_mass").slope)   # for the limit only; no value is converted

LIMITS: dict[str, tuple[float, float, str, str]] = {
    # input: (lowest, highest, unit, source of the limit)
    "sbp_mmhg": (70, 270, "mmHg", GLOBORISK),
    "dbp_mmhg": (30, 200, "mmHg", ENGINEERING),
    "bmi": (10, 80, "kg/m2", GLOBORISK),
    "total_cholesterol_mmol_l": (*_TC, "mmol/L", GLOBORISK),
    "total_cholesterol_mg_dl": (_TC[0] * _MG, _TC[1] * _MG, "mg/dL", GLOBORISK + ", in mg/dL"),
    "hdl_mg_dl": (10, 200, "mg/dL", ENGINEERING),
    "non_hdl_mg_dl": (25, _TC[1] * _MG, "mg/dL", ENGINEERING),
    "fasting_glucose_mg_dl": (40, 1000, "mg/dL", ENGINEERING),
    "hba1c_pct": (3, 20, "%", ENGINEERING),
}
# Framingham 2008: participants were examined "between 30 and 74 years of age" (abstract, PMID 18212285, read
# 2026-12-23). Completed years, like the other models.
FRAMINGHAM_AGE = (30, 74)


def problem(name: str, value) -> str | None:
    """Why the value cannot be used, or None. Names the unit so that a unit error is easy to find."""
    lo, hi, unit, _ = LIMITS[name]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return f"{name} must be a finite number"
    if not lo <= value <= hi:
        return f"{name} is outside the accepted range {lo:g} to {hi:g} {unit}; check the unit"
    return None
