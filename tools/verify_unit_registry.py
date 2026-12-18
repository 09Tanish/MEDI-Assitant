"""Check preventvital/dataquality/unit_registry.json against the official UCUM essence file (Phase 20, DQ-03).

    python -I tools/verify_unit_registry.py /path/to/ucum-essence.xml

The essence file is NOT in the repository (it is downloaded separately; see the registry's `ucum_source`). The
script reads it as untrusted XML (defusedxml if present, otherwise the standard parser with no entity expansion
of external resources), confirms its SHA-256 matches the registry, then checks:

  1. every SI prefix the registry relies on has the value printed in the essence file;
  2. the customary-unit definitions the registry relies on ([lb_av], [gr], [in_i], [ft_i], m[Hg], U, kat);
  3. [IU] is flagged arbitrary and Cel / [degF] are special (non-ratio) units;
  4. every ratio between registry units of the same dimension equals the ratio implied by those definitions.

Exit 0 when everything matches, 1 otherwise.
"""
from __future__ import annotations

import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "preventvital" / "dataquality" / "unit_registry.json"

PREFIXES = {"k": "1e3", "d": "1e-1", "c": "1e-2", "m": "1e-3", "u": "1e-6", "n": "1e-9", "p": "1e-12"}
# unit code in the essence file -> (value, unit) as printed there
DEFINITIONS = {"[gr]": ("64.79891", "mg"), "[lb_av]": ("7000", "[gr]"), "[in_i]": ("2.54", "cm"),
               "[ft_i]": ("12", "[in_i]"), "m[Hg]": ("133.3220", "kPa"), "U": ("1", "umol/min"),
               "kat": ("1", "mol/s")}
# expected exact ratios between registry units (registry code pairs), derived from the definitions above
EXPECTED = [("lb", "kg", Fraction("64.79891") * 7000 / 1000 / 1000),
            ("in", "cm", Fraction("2.54")), ("ft", "in", Fraction(12)),
            ("mmHg", "kPa", Fraction("133.3220") / 1000),
            ("U/L", "µkat/L", Fraction(1, 60)),
            ("g/dL", "g/L", Fraction(10)), ("mg/dL", "mg/L", Fraction(10)), ("mmol/L", "µmol/L", Fraction(1000))]


def _parse(path: Path):
    try:
        from defusedxml import ElementTree as ET  # type: ignore
    except ImportError:  # the standard parser does not fetch external entities
        from xml.etree import ElementTree as ET  # nosec B405 - local file, verified by SHA-256 first
    return ET.parse(path).getroot()  # nosec B314


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    xml = Path(argv[1])
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    digest = hashlib.sha256(xml.read_bytes()).hexdigest()
    problems: list[str] = []
    if digest != reg["ucum_source"]["sha256"]:
        problems.append(f"essence file sha256 {digest} differs from the registry's {reg['ucum_source']['sha256']}")
    root = _parse(xml)
    if root.get("version") != reg["ucum_source"]["ucum_version"]:
        problems.append(f"essence version {root.get('version')} != registry {reg['ucum_source']['ucum_version']}")
    ns = "{http://unitsofmeasure.org/ucum-essence}"
    prefixes = {p.get("Code"): p.find(ns + "value").get("value") for p in root.iter(ns + "prefix")}
    for code, val in PREFIXES.items():
        if prefixes.get(code) is None or Fraction(prefixes[code]) != Fraction(val):
            problems.append(f"prefix {code}: essence {prefixes.get(code)} != {val}")
    units = {u.get("Code"): u for u in root.iter(ns + "unit")}
    for code, (value, unit) in DEFINITIONS.items():
        u = units.get(code)
        if u is None:
            problems.append(f"{code}: not in essence file")
            continue
        v = u.find(ns + "value")
        if Fraction(v.get("value")) != Fraction(value) or v.get("Unit") != unit:
            problems.append(f"{code}: essence {v.get('value')} {v.get('Unit')} != {value} {unit}")
    if units.get("[IU]") is None or units["[IU]"].get("isArbitrary") != "yes":
        problems.append("[IU] is not flagged arbitrary in the essence file")
    for code in ("Cel", "[degF]"):
        if units.get(code) is None or units[code].get("isSpecial") != "yes":
            problems.append(f"{code} is not a special unit in the essence file")
    to_base = {c: Fraction(u["to_base"]) for c, u in reg["units"].items() if not u["to_base"].startswith("affine")}
    for a, b, expected in EXPECTED:
        got = to_base[a] / to_base[b]
        if got != expected:
            problems.append(f"registry ratio {a}/{b} = {got} != {expected}")
    for p in problems:
        print("MISMATCH", p)
    print(f"checked {len(PREFIXES)} prefixes, {len(DEFINITIONS)} definitions, {len(EXPECTED)} registry ratios: "
          f"{'OK' if not problems else f'{len(problems)} problem(s)'}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
