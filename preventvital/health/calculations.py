"""
Deterministic, mathematically defined calculations (PR 9). Pure functions.

Only BMI is implemented. It is reported as a number with its formula, inputs, units and limitations. No category,
cut-off or label ("underweight", "overweight", ...) is applied: BMI cut-offs, including population-specific ones,
are clinical thresholds that have not been approved for PreventVital [CLINICAL].
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

BMI_FORMULA_VERSION = "bmi-1.0.0"
BMI_FORMULA = "weight (kg) / height (m)²"
BMI_UNIT = "kg/m2"
BMI_LIMITATIONS = (
    "BMI is weight divided by height squared. It does not measure body fat or show where fat is carried.",
    "PreventVital does not interpret BMI: no category or cut-off is applied, because cut-offs have not been "
    "clinically approved for this service.",
    "For children and teenagers BMI has to be read against age- and sex-specific growth references, which "
    "PreventVital does not do.",
    "BMI is not meaningful in the usual way during pregnancy.",
    "The height used may have been measured on a different day from the weight.",
    "Self-estimated heights and weights make the result less reliable.",
)


def bmi(weight_kg: Decimal, height_cm: Decimal) -> Decimal:
    if weight_kg <= 0 or height_cm <= 0:
        raise ValueError("weight and height must be positive")
    m = height_cm / Decimal(100)
    return (weight_kg / (m * m)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def pick_height(weight_at, heights: list[dict]) -> dict | None:
    """The height measured on or before the weight (latest such), else the earliest height after it.

    `heights`: dicts with `measured_at` (datetime) and `id`. Deterministic: ties broken by id."""
    if not heights:
        return None
    before = [h for h in heights if h["measured_at"] <= weight_at]
    if before:
        return max(before, key=lambda h: (h["measured_at"], h["id"]))
    return min(heights, key=lambda h: (h["measured_at"], h["id"]))
