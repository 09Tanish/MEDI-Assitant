"""Extract the India parameters of Globorisk from the authors' MIT-licensed R package (Phase 23, CR-05).

  python tools/extract_globorisk.py <clone of github.com/boyercb/globorisk> <commit>

Needs the third-party `rdata` package (not a runtime dependency; run it in a separate environment). Writes
preventvital/cardio/globorisk_india.json (India, latest baseline year) and
tests/cardio/globorisk_reference_rows.json (rows needed to reproduce the package's own published example output).
Values are copied, never adjusted.
"""
import hashlib
import json
import sys
from pathlib import Path

import rdata

ROOT = Path(__file__).resolve().parents[1]
YEAR = 2020   # the latest baseline year the package provides

src, commit = Path(sys.argv[1]), sys.argv[2]
raw = src / "R" / "sysdata.rda"
d = rdata.read_rda(raw)
coefs, rf, cv = d["coefs"], d["rf"], d["cvdr"]


def means(iso, sex, agec):
    r = rf[(rf.iso == iso) & (rf.sex == sex) & (rf.agec == agec)].iloc[0]
    return {k: float(r[f"mean_{k}"]) for k in ("sbp", "tc", "dm", "smk", "bmi")}


def rates(iso, sex, age, year):
    r = cv[(cv.iso == iso) & (cv.sex == sex) & (cv.age == age) & (cv.year == year) & (cv.type == "FNF")].iloc[0]
    return [float(r[f"cvd_{t}"]) for t in range(10)]


def coef(kind):
    r = coefs[(coefs.type == kind) & (coefs.lac == 0)].iloc[0]
    return {k: float(v) for k, v in r.items() if k not in ("type", "lac") and v == v}


prov = {"package": "globorisk (R), Boyer, Danaei, Hajifathalian, Ueda, Carrillo-Larco",
        "repository": "https://github.com/boyercb/globorisk", "commit": commit, "package_version": "1.0.2",
        "licence": "MIT, Copyright (c) 2021 globorisk authors", "sysdata_sha256": hashlib.sha256(
            raw.read_bytes()).hexdigest()}
out = {"source": prov, "country": "IND", "baseline_year": YEAR, "sex_coding": {"male": 0, "female": 1},
       "coefficients": {"lab": coef("lab"), "office": coef("office")},
       "means": {s: {str(a): means("IND", c, a) for a in range(1, 10)} for s, c in (("male", 0), ("female", 1))},
       "baseline_rates": {s: {str(a): rates("IND", c, a, YEAR) for a in range(40, 81)}
                          for s, c in (("male", 0), ("female", 1))}}
(ROOT / "preventvital/cardio/globorisk_india.json").write_text(json.dumps(out, indent=1) + "\n")
ex = [("AFG", 1, 52, 2000), ("AFG", 0, 60, 2000), ("USA", 0, 65, 2020)]
rows = [{"iso": i, "sex": s, "age": a, "year": y, "means": means(i, s, a // 5 - 7), "rates": rates(i, s, a, y)}
        for i, s, a, y in ex]
(ROOT / "tests/cardio/globorisk_reference_rows.json").write_text(json.dumps({"source": prov, "rows": rows},
                                                                           indent=1) + "\n")
