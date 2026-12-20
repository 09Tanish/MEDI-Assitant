"""
Build the Phase 20B fresh data-quality evaluation set (evaluation/data_quality/independent_v1/cases.json).

Expected outcomes do NOT come from PreventVital code:
  * numeric conversions: computed by `pint` (an independent units library) from unit expressions written here;
  * analyte conversions: pint with the ChEBI molar masses read on 2026-12-20 (copied below as literals, not read
    from preventvital/dataquality/analyte_conversions.json);
  * refusals: the written DQ policy (cross-dimension never converted, conventions not performed), stated per case;
  * same-day pairs: an independent re-implementation of the "consistent within printed precision" rule using pint.

Values come from a seeded generator. Run once, then freeze:
  PYTHONPATH=. python tools/build_dq_independent_set.py --write
  (records the SHA-256 in evaluation/data_quality/independent_v1/FROZEN.json; refuses to overwrite a frozen set)

Limitation [stated in the results]: the generator, the policy statements and the system were written by the same
engineering author. The pint oracle makes the numeric expectations implementation-independent; it does not make the
evaluation author-independent (W17 stays open).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "evaluation" / "data_quality" / "independent_v1"
SEED = 20261220

# printed unit -> pint expression (written from UCUM meanings, independently of unit_registry.json)
PINT = {
    "g/L": "g/L", "g/dL": "g/dL", "mg/dL": "mg/dL", "mg/L": "mg/L", "µg/dL": "ug/dL", "µg/L": "ug/L",
    "ng/mL": "ng/mL", "ng/dL": "ng/dL", "pg/mL": "pg/mL",
    "mol/L": "mol/L", "mmol/L": "mmol/L", "µmol/L": "umol/L", "nmol/L": "nmol/L", "pmol/L": "pmol/L",
    "µkat/L": "ukat/L", "U/L": "umol/min/L",
    "10^3/µL": "1e3/uL", "10^6/µL": "1e6/uL", "/cumm": "1/uL", "10^9/L": "1e9/L", "10^12/L": "1e12/L",
    "kg": "kg", "g": "g", "lb": "lb", "m": "m", "cm": "cm", "mm": "mm", "in": "inch", "ft": "ft",
    "mmHg": "mmHg", "kPa": "kPa", "°C": "degC", "°F": "degF", "fL": "fL", "pg": "pg",
}
GROUPS = [["g/L", "g/dL", "mg/dL", "mg/L", "µg/dL", "µg/L", "ng/mL", "ng/dL", "pg/mL"],
          ["mol/L", "mmol/L", "µmol/L", "nmol/L", "pmol/L"], ["µkat/L", "U/L"],
          ["10^3/µL", "10^6/µL", "/cumm", "10^9/L", "10^12/L"], ["kg", "g", "lb"], ["m", "cm", "mm", "in", "ft"],
          ["mmHg", "kPa"], ["°C", "°F"]]
# ChEBI masses read 2026-12-20 (CHEBI:17234, 16113, 16737)
MOLAR = {"glucose_fasting": ("180.156", "mg/dL", "mmol/L"), "cholesterol_total": ("386.664", "mg/dL", "mmol/L"),
         "hdl_cholesterol": ("386.664", "mg/dL", "mmol/L"), "creatinine": ("113.12", "mg/dL", "µmol/L")}
NOT_PERFORMED = [("triglycerides", "mg/dL", "mmol/L"), ("vitamin_d_25oh", "ng/mL", "nmol/L"),
                 ("vitamin_b12", "pg/mL", "pmol/L"), ("hba1c", "%", "mmol/mol")]
CROSS_DIMENSION = [("mg/dL", "mmol/L", "analyte-specific: generic converter must refuse"),
                   ("%", "mmol/mol", "policy: HbA1c systems are never interconverted as units"),
                   ("mEq/L", "mmol/L", "policy: valence-dependent"), ("IU/L", "U/L", "arbitrary [IU]"),
                   ("mg/dL", "kg", "different dimension"), ("mmHg", "°C", "different dimension"),
                   ("10^3/µL", "g/dL", "different dimension"), ("cm", "kg", "different dimension")]


def _value(rng: random.Random) -> str:
    mag = rng.choice([0.01, 0.1, 1, 10, 100, 1000])
    dp = rng.choice([0, 1, 2])
    return f"{rng.uniform(1, 9.99) * mag:.{dp}f}" if mag >= 1 else f"{rng.uniform(1, 9.99) * mag:.{dp + 2}f}"


def build() -> dict:
    import pint
    ureg = pint.UnitRegistry(non_int_type=Decimal)
    Q = ureg.Quantity

    def amount(v: str, expr: str):
        if expr in ("degC", "degF"):
            return Q(Decimal(v), ureg.Unit(expr))
        return Decimal(v) * ureg.parse_expression(expr)

    def convert_to(q, expr: str) -> Decimal:
        if expr in ("degC", "degF"):
            return q.to(ureg.Unit(expr)).magnitude
        target = ureg.parse_expression(expr)
        return (q / target).to("dimensionless").magnitude
    rng = random.Random(SEED)
    conv = []
    for g in GROUPS:
        for a in g:
            for b in g:
                if a == b:
                    continue
                v = _value(rng)
                if a in ("°C", "°F"):
                    v = f"{rng.uniform(35, 41) if a == '°C' else rng.uniform(95, 106):.1f}"
                exp = convert_to(amount(v, PINT[a]), PINT[b])
                conv.append({"id": f"IC{len(conv) + 1:03d}", "kind": "unit", "value": v, "from": a, "to": b,
                             "expected": "converted", "expected_value": str(exp),
                             "oracle": f"pint {pint.__version__}"})
    for a, b, why in CROSS_DIMENSION:
        conv.append({"id": f"IC{len(conv) + 1:03d}", "kind": "unit", "value": "5", "from": a, "to": b,
                     "expected": "refused", "policy": why})
    analyte = []
    for tid, (mm, mu, su) in MOLAR.items():
        for _ in range(4):
            v = f"{rng.uniform(0.6, 300):.0f}" if tid != "creatinine" else f"{rng.uniform(0.4, 6):.2f}"
            q = amount(v, PINT[mu]) / Q(Decimal(mm), "g/mol")
            analyte.append({"id": f"IA{len(analyte) + 1:03d}", "test_id": tid, "value": v, "from": mu, "to": su,
                            "expected": "performed", "expected_value": str(convert_to(q, PINT[su])),
                            "oracle": f"pint {pint.__version__}; ChEBI molar mass {mm}"})
            back = convert_to(q, PINT[su])
            bv = str(Decimal(str(back)).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))
            analyte.append({"id": f"IA{len(analyte) + 1:03d}", "test_id": tid, "value": bv, "from": su, "to": mu,
                            "expected": "performed",
                            "expected_value": str(convert_to(amount(bv, PINT[su]) * Q(Decimal(mm), "g/mol"),
                                                             PINT[mu])),
                            "oracle": f"pint {pint.__version__}; ChEBI molar mass {mm}"})
    for tid, a, b in NOT_PERFORMED:
        analyte.append({"id": f"IA{len(analyte) + 1:03d}", "test_id": tid, "value": "5", "from": a, "to": b,
                        "expected": "not_performed", "policy": "convention or regression: never performed"})
    pairs = []
    for i in range(24):
        mass = rng.randint(70, 240)
        mmol = amount(str(mass), "mg/dL") / Q(Decimal("180.156"), "g/mol")
        printed = convert_to(mmol, "mmol/L").quantize(Decimal("0.1"), rounding=ROUND_HALF_EVEN)
        if i % 2:  # perturb half the pairs by a clearly different value
            printed += Decimal(rng.choice(["0.6", "-0.6", "1.2", "-1.5"]))
        # independent rule: either direction, converted with pint and rounded to the other's printed decimals
        a2b = convert_to(mmol, "mmol/L").quantize(Decimal("0.1"), rounding=ROUND_HALF_EVEN)
        b2a = convert_to(amount(str(printed), "mmol/L") * Q(Decimal("180.156"), "g/mol"), "mg/dL").quantize(
            Decimal("1"), rounding=ROUND_HALF_EVEN)
        consistent = a2b == printed or b2a == mass
        pairs.append({"id": f"IP{i + 1:03d}", "test_id": "glucose_fasting",
                      "a": {"value": str(mass), "unit": "mg/dL"}, "b": {"value": str(printed), "unit": "mmol/L"},
                      "expected": "duplicate_candidate" if consistent else "conflict"})
    return {"benchmark": "phase20b-data-quality-fresh", "version": "independent_v1", "seed": SEED,
            "generated_with": "tools/build_dq_independent_set.py", "note": __doc__.strip().splitlines()[0],
            "limitation": "Implementation-independent numeric oracle (pint); same engineering author as the system. "
                          "Not an author-independent evaluation.",
            "conversion": conv, "analyte": analyte, "same_day_pairs": pairs}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    data = build()
    raw = (json.dumps(data, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    if not args.write:
        print(f"{len(data['conversion'])} conversion, {len(data['analyte'])} analyte, "
              f"{len(data['same_day_pairs'])} pair cases; sha256 {hashlib.sha256(raw).hexdigest()}")
        return 0
    frozen = OUT_DIR / "FROZEN.json"
    if frozen.exists():
        print("already frozen; refusing to overwrite")
        return 1
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "cases.json").write_bytes(raw)
    frozen.write_text(json.dumps({"file": "cases.json", "sha256": hashlib.sha256(raw).hexdigest(),
                                  "frozen": "2026-12-20", "rule": "Frozen before the first evaluator run. Any "
                                  "change needs a new version and both results reported."}, indent=1) + "\n")
    print("written and frozen")
    return 0


if __name__ == "__main__":
    sys.exit(main())
