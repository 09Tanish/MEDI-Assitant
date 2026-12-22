"""Reference reproduction of published examples (Phase 23, CR-14).

Mathematical correctness only: passing these says the code reproduces the published arithmetic, not that any model
is valid for a person or a population.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import equations as E
from . import globorisk, le8

def _case(name, expected, got, tol, kind="match"):
    return {"case": name, "expected": expected, "got": got, "tolerance": tol, "kind": kind,
            "passed": abs(got - expected) <= tol + 1e-12}


def run_all() -> list[dict]:
    out = []
    ref = E.coefficients()["pce_2013"]["reference_examples"]
    p = ref["profile"]
    for g, pub in ref["published"].items():
        k = E.coefficients()["pce_2013"]["groups"][g]
        exact = E.pce_2013(group=g, age=p["age"], total_cholesterol_mg_dl=p["total_cholesterol_mg_dl"],
                           hdl_mg_dl=p["hdl_mg_dl"], sbp_mmhg=p["sbp_mmhg"], bp_treated=p["bp_treated"],
                           smoker=p["smoker"], diabetes=p["diabetes"])
        out.append(_case(f"pce_2013 {g}: linear predictor vs published Table A sum", pub["sum"],
                         round(exact.linear_predictor, 3), 0.011))
        out.append(_case(f"pce_2013 {g}: published sum -> published risk (survival transform), 1 dp",
                         pub["risk_pct"], round((1 - k["s10"] ** math.exp(pub["sum"] - k["mean"])) * 100, 1), 0.0))
        out.append(_case(f"pce_2013 {g}: exact risk vs published risk (published values are rounded)",
                         pub["risk_pct"], exact.risk_percent_1dp, 0.15))
    k = E.coefficients()["framingham_bmi_2008"]["coefficients"]
    means = {"male": (3.72033, 3.17187, 4.81871, 0.8975, 4.92633, 0.1025, 0.26817, 0.27187, 23.42494),
             "female": (3.67602, 3.25623, 4.74785, 0.8553, 4.90344, 0.1447, 0.01607, 0.26391, 25.35218)}
    for sex, (lage, lbmi, lsu, pu, lst, pt, smk, dm, pub) in means.items():
        c = k[sex]
        got = (c["ln_age"] * lage + c["ln_bmi"] * lbmi + c["ln_sbp_untreated"] * lsu * pu
               + c["ln_sbp_treated"] * lst * pt + c["smoker"] * smk + c["diabetes"] * dm)
        out.append(_case(f"framingham_bmi_2008 {sex}: Mansoori Table 4 CARRS reference sum", pub, round(got, 5), 0.002))
    # Globorisk: output printed in the authors' package documentation (laboratory version).
    rows_path = Path(__file__).resolve().parents[2] / "tests" / "cardio" / "globorisk_reference_rows.json"
    if rows_path.exists():   # reference rows for other countries are test data, not shipped in the package
        rows = json.loads(rows_path.read_text())["rows"]
        people = [dict(female=1, age=52, sbp=140, tc=4.5, diabetes=1, smoker=0),
                  dict(female=0, age=60, sbp=160, tc=5, diabetes=1, smoker=1),
                  dict(female=0, age=65, sbp=170, tc=5, diabetes=1, smoker=1)]
        for row, person, pub in zip(rows, people, (0.3559493, 0.6000554, 0.2284217), strict=True):
            got = globorisk.ten_year_risk(version="lab", coef=globorisk.parameters()["coefficients"]["lab"],
                                          means=row["means"], rates=row["rates"], **person)
            out.append(_case(f"globorisk lab {row['iso']} {row['year']}: package documentation output", pub,
                             round(got, 7), 1.5e-7))
    # LE8 band edges straight from Table 1.
    edges = [(le8.physical_activity(150), 100), (le8.physical_activity(149), 90), (le8.physical_activity(0), 0),
             (le8.sleep(7), 100), (le8.sleep(9), 90), (le8.sleep(10), 40), (le8.sleep(3.9), 0),
             (le8.bmi(24.9), 100), (le8.bmi(25), 70), (le8.bmi(40), 0),
             (le8.bmi(22.9, "asian_pacific_alternative"), 100), (le8.bmi(23, "asian_pacific_alternative"), 75),
             (le8.blood_lipids(129, False), 100), (le8.blood_lipids(130, True), 40), (le8.blood_lipids(220, False), 0),
             (le8.blood_pressure(119, 79, False), 100), (le8.blood_pressure(125, 79, False), 75),
             (le8.blood_pressure(125, 80, False), 50), (le8.blood_pressure(160, 70, True), 0),
             (le8.blood_glucose(diabetes=True, hba1c_pct=7.0), 30), (le8.blood_glucose(diabetes=False,
                                                                                       hba1c_pct=5.6), 100),
             (le8.nicotine("former_quit_5y_or_more", True), 55), (le8.nicotine("current_smoker", True), 0),
             (le8.diet(15), 100), (le8.diet(3), 0)]
    for i, (m, exp) in enumerate(edges):
        out.append(_case(f"le8 {m.metric} edge {i}", exp, m.points if m.points is not None else -1, 0))
    return out
