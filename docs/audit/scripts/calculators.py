"""Behaviour checks of the cardiovascular calculators: published examples, direction of effect, boundaries, wrong units."""
import itertools, json, sys
sys.path.insert(0, ".")
from preventvital.cardio import equations as E, globorisk as G
out = {}
ex = dict(age=55, total_cholesterol_mg_dl=213, hdl_mg_dl=50, sbp_mmhg=120, bp_treated=False, smoker=False, diabetes=False)
out["pce_published_example_percent"] = {g: round(100 * E.pce_2013(group=g, **ex).risk, 1) for g in E.PCE_GROUPS}   # Goff 2014: 2.1, 3.0, 5.3, 6.1
def sweep(name, fn, grid, up):
    n = bad = 0; samples = []
    keys = list(grid)
    for vals in itertools.product(*grid.values()):
        base = dict(zip(keys, vals))
        for k, sign in up.items():
            vs = grid[k]; i = vs.index(base[k])
            if i + 1 == len(vs): continue
            a, b = fn(**base).risk, fn(**{**base, k: vs[i + 1]}).risk; n += 1
            if (b - a) * sign < -1e-9:
                bad += 1
                if len(samples) < 3: samples.append([k, base, vs[i + 1], round(100 * a, 2), round(100 * b, 2)])
    out[name] = {"comparisons": n, "against_expected_direction": bad, "samples": samples}
P = dict(age=[40, 50, 60, 70, 79], total_cholesterol_mg_dl=[140, 200, 260], hdl_mg_dl=[30, 50, 80], sbp_mmhg=[110, 140, 170], bp_treated=[False, True], smoker=[False, True], diabetes=[False, True])
for g in E.PCE_GROUPS:
    sweep("pce " + g, lambda g=g, **k: E.pce_2013(group=g, **k), P, dict(age=1, total_cholesterol_mg_dl=1, hdl_mg_dl=-1, sbp_mmhg=1, smoker=1, diabetes=1))
for s in ("male", "female"):
    sweep("framingham " + s, lambda s=s, **k: E.framingham_bmi_2008(sex=s, **k), dict(age=[30, 50, 70], bmi=[18, 25, 35], sbp_mmhg=[110, 140, 170], bp_treated=[False, True], smoker=[False, True], diabetes=[False, True]), dict(age=1, bmi=1, sbp_mmhg=1, smoker=1, diabetes=1))
    sweep("globorisk office " + s, lambda s=s, **k: G.india(version="office", sex=s, **k), dict(age=[40, 55, 70, 80], sbp_mmhg=[110, 140, 170], bmi=[18, 25, 35], smoker=[False, True]), dict(age=1, sbp_mmhg=1, bmi=1, smoker=1))
    sweep("globorisk lab " + s, lambda s=s, **k: G.india(version="lab", sex=s, **k), dict(age=[40, 55, 70, 80], sbp_mmhg=[110, 140, 170], total_cholesterol_mmol_l=[3.5, 5, 7], diabetes=[False, True], smoker=[False, True]), dict(age=1, sbp_mmhg=1, total_cholesterol_mmol_l=1, diabetes=1, smoker=1))
def t(f):
    try: return round(100 * f().risk, 2)
    except Exception as e: return type(e).__name__ + ": " + str(e)[:70]
wm = lambda **k: t(lambda: E.pce_2013(group="white_male", **{**ex, **k}))   # noqa: E731
out["unusual_input"] = {"pce cholesterol entered in mmol/L (5.5)": wm(total_cholesterol_mg_dl=5.5), "pce sbp 12": wm(sbp_mmhg=12), "pce sbp 900": wm(sbp_mmhg=900), "pce hdl 1.3": wm(hdl_mg_dl=1.3), "pce age 39": wm(age=39),
    "framingham bmi 250": t(lambda: E.framingham_bmi_2008(sex="male", age=50, bmi=250, sbp_mmhg=120, bp_treated=False, smoker=False, diabetes=False)), "framingham age 5": t(lambda: E.framingham_bmi_2008(sex="male", age=5, bmi=25, sbp_mmhg=120, bp_treated=False, smoker=False, diabetes=False)),
    "globorisk cholesterol in mg/dL (210)": t(lambda: G.india(version="lab", sex="male", age=50, sbp_mmhg=130, smoker=False, diabetes=False, total_cholesterol_mmol_l=210))}
print(json.dumps(out, indent=1))
