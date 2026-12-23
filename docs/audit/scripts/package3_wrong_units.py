"""Audit package 3 (AUD-04-002): is every wrong-unit input refused by every model that takes the field?

    PYTHONPATH=<code tree> python docs/audit/scripts/package3_wrong_units.py OUT.json
"""
import json
import sys
from pathlib import Path

from preventvital.cardio import equations as E, globorisk, le8

LIST = Path(__file__).resolve().parents[1] / "datasets" / "package3_wrong_units_v1.json"
FLAGS = dict(bp_treated=False, smoker=False, diabetes=False)
BASE = {
    **{f"pce_2013:{g}": (lambda k, g=g: E.pce_2013(group=g, **k),
                         dict(age=55, total_cholesterol_mg_dl=213, hdl_mg_dl=50, sbp_mmhg=120, **FLAGS)) for g in E.PCE_GROUPS},
    **{f"framingham_bmi_2008:{s}:{r}": (lambda k, s=s, r=r: E.framingham_bmi_2008(sex=s, reference_set=r, **k),
                                        dict(age=50, bmi=25, sbp_mmhg=130, **FLAGS))
       for s in ("male", "female") for r in E.FRAMINGHAM_REFERENCE_SETS},
    **{f"globorisk_lab_india:{s}": (lambda k, s=s: globorisk.india(version="lab", sex=s, **k),
                                    dict(age=50, sbp_mmhg=130, smoker=False, diabetes=False, total_cholesterol_mmol_l=5.0))
       for s in ("male", "female")},
    **{f"globorisk_office_india:{s}": (lambda k, s=s: globorisk.india(version="office", sex=s, **k),
                                       dict(age=50, sbp_mmhg=130, smoker=False, bmi=25)) for s in ("male", "female")},
}
LE8 = {"sbp_mmhg": lambda v: le8.blood_pressure(v, 76, False), "dbp_mmhg": lambda v: le8.blood_pressure(118, v, False),
       "bmi": le8.bmi, "non_hdl_mg_dl": lambda v: le8.blood_lipids(v, False),
       "fasting_glucose_mg_dl": lambda v: le8.blood_glucose(diabetes=False, fasting_glucose_mg_dl=v),
       "hba1c_pct": lambda v: le8.blood_glucose(diabetes=True, hba1c_pct=v)}


def models_for(field):
    yield from ((name, fn, base) for name, (fn, base) in BASE.items() if field in base)


def main() -> int:
    data, rows = json.loads(LIST.read_text()), []
    for name, (fn, base) in BASE.items():
        assert 0 < fn(base).risk < 1, name            # the unchanged inputs are accepted
    for x in data["inputs"]:
        accepted, tried = [], 0
        for name, fn, base in models_for(x["field"]):
            tried += 1
            try:
                accepted.append([name, fn({**base, x["field"]: x["value"]}).risk_percent_1dp])
            except (E.InvalidInput, E.NotApplicable):
                pass
        if x["field"] in LE8:
            tried += 1
            m = LE8[x["field"]](x["value"])
            if m.status == "scored":
                accepted.append(["le8", m.points])
        assert tried, x
        rows.append({**x, "models": tried, "refused_by_every_model": not accepted, "accepted_by": accepted})
    res = {"inputs": len(rows), "refused_by_every_model": sum(r["refused_by_every_model"] for r in rows), "rows": rows}
    Path(sys.argv[1]).write_text(json.dumps(res, indent=1) + "\n")
    print({k: v for k, v in res.items() if k != "rows"}, [(r["field"], r["value"]) for r in rows if not r["refused_by_every_model"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
