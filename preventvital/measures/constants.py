"""Stored conversion constants, read from their single source (audit package 3, AUD-04-006).

A molar mass and the HbA1c equation are stored only in `analyte_conversions.json`; relations between units of one
dimension only in `unit_registry.json`. The laboratory catalogue builds the factors for its canonical units from here
when it is loaded. This module converts nothing and says nothing about approval: the evidence-cited conversion service
(`analyte.py`, `clinical_use: not_approved`) stays separate and is still not called by any clinical engine.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from . import analyte, units


class ConstantError(ValueError):
    """The registries hold no constant for this test and pair of units."""


@dataclass(frozen=True)
class Factor:
    """`canonical = value x slope + intercept`, and what the numbers rest on."""
    slope: Decimal
    intercept: Decimal
    basis: str


def _decimal(f: Fraction) -> Decimal:
    return (Decimal(f.numerator) / Decimal(f.denominator)).normalize() + 0


def _ratio(unit: str, canonical: str) -> tuple[Fraction, bool]:
    reg = units.get_registry()
    a, b = reg.resolve(unit), reg.resolve(canonical)
    if not a or not b or not a.to_base or not b.to_base:
        raise ConstantError(f"unknown unit: {unit} or {canonical}")
    return a.to_base / b.to_base, a.dimension == b.dimension


def factor(test_id: str, unit: str, canonical: str, source: str) -> Factor:
    if source == "unit_registry":
        ratio, same = _ratio(unit, canonical)
        if not same:
            raise ConstantError(f"{test_id}: {unit} and {canonical} do not measure the same kind of quantity")
        return Factor(_decimal(ratio), Decimal(0), f"unit registry: 1 {unit} = {format(_decimal(ratio), 'f')} {canonical}")
    entry = analyte.entry(test_id) or {}
    if source == "equation":
        eq = entry.get("equation") or {}
        if (eq.get("from_unit"), eq.get("to_unit")) != (unit, canonical):
            raise ConstantError(f"{test_id}: no stored equation from {unit} to {canonical}")
        return Factor(Decimal(eq["slope"]), Decimal(eq["intercept"]),
                      f"IFCC-NGSP equation: {canonical} = {eq['slope']} x {unit} + {eq['intercept']}")
    if source == "molar_mass":
        if entry.get("kind") != "molar_mass" or (entry["mass_unit"], entry["substance_unit"]) != (canonical, unit):
            raise ConstantError(f"{test_id}: no stored molar mass for {unit} to {canonical}")
        mass = entry["evidence"]["molar_mass_g_per_mol"]
        return Factor(_decimal(_ratio(unit, canonical)[0] * Fraction(mass)), Decimal(0),
                      f"{entry['evidence']['label']} molar mass {mass} g/mol")
    raise ConstantError(f"{test_id}: unknown source {source!r}")
