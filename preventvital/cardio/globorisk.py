"""Globorisk 10-year risk of fatal or non-fatal heart attack or stroke, India parameters (Phase 23, CR-05).

Port of the calculation in the R package `globorisk` 1.0.2, published by the model's authors under the MIT licence
(Copyright (c) 2021 globorisk authors; notice in GLOBORISK_LICENSE.md). Papers: Hajifathalian 2015 (doi
10.1016/S2213-8587(15)00081-9) and Ueda 2017 (doi 10.1016/S2213-8587(17)30015-3).

Risk = 1 - product over t = 0..9 of exp(-rate_t * HR_t). HR_t uses values centred on the country's age-sex means
and effects that change with age. Mathematical reproduction only; not approved for any person.
"""
from __future__ import annotations

import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

from .equations import InvalidInput, NotApplicable, Result, _flag, _pos

PATH = Path(__file__).with_name("globorisk_india.json")
AGE_MIN, AGE_MAX = 40, 80   # the package refuses age < 40 and is "not calibrated" above 80


@lru_cache(maxsize=1)
def parameters() -> dict:
    return json.loads(PATH.read_text())


@lru_cache(maxsize=1)
def parameters_sha256() -> str:
    return hashlib.sha256(PATH.read_bytes()).hexdigest()


def ten_year_risk(*, version: str, coef: dict, means: dict, rates: list[float], female: int, age: int, sbp: float,
                  smoker: int, tc: float | None = None, diabetes: int | None = None,
                  bmi: float | None = None) -> float:
    """The package's calculation for one person and explicit country parameters (used for its published examples)."""
    s, k = sbp / 10 - means["sbp"], smoker - means["smk"]
    if version == "lab":
        c, d = tc - means["tc"], diabetes - means["dm"]
    elif version == "office":
        b = bmi / 5 - means["bmi"]
    else:
        raise InvalidInput("version must be lab or office")
    cum = 0.0
    for t, rate in enumerate(rates):
        a = age + t
        if version == "lab":
            lp = (s * coef["main_sbpc"] + c * coef["main_tcc"] + d * coef["main__Idm_1"] + k * coef["main_smok"]
                  + female * d * coef["main_sexdm"] + female * k * coef["main_sexsmok"]
                  + a * (s * coef["tvc_sbpc"] + c * coef["tvc_tcc"] + d * coef["tvc_dm"] + k * coef["tvc_smok"]))
        else:
            lp = (s * coef["main_sbpc"] + b * coef["main_bmi5c"] + k * coef["main_smokc"]
                  + female * k * coef["main_sexsmokc"]
                  + a * (s * coef["tvc_sbpc"] + k * coef["tvc_smokc"] + b * coef["tvc_bmi5c"]))
        cum += rate * math.exp(lp)
    return 1 - math.exp(-cum)


def india(*, version: str, sex: str, age, sbp_mmhg, smoker, total_cholesterol_mmol_l=None, diabetes=None,
          bmi=None) -> Result:
    p = parameters()
    if sex not in p["sex_coding"]:
        raise InvalidInput("sex must be 'male' or 'female'")
    age = math.trunc(_pos("age", age))
    if not AGE_MIN <= age <= AGE_MAX:
        raise NotApplicable(f"age {age} outside the package's range {AGE_MIN}-{AGE_MAX}")
    if version not in p["coefficients"]:
        raise InvalidInput("version must be lab or office")
    kw = {"sbp": _pos("sbp_mmhg", sbp_mmhg), "smoker": int(_flag("smoker", smoker))}
    if version == "lab":
        kw |= {"tc": _pos("total_cholesterol_mmol_l", total_cholesterol_mmol_l),
               "diabetes": int(_flag("diabetes", diabetes))}
    else:
        kw["bmi"] = _pos("bmi", bmi)
    # the package's plausibility warnings are refusals here: an implausible input never yields a number
    if not 70 <= kw["sbp"] <= 270 or not 1.75 <= kw.get("tc", 5) <= 20 or not 10 <= kw.get("bmi", 25) <= 80:
        raise InvalidInput("value outside the package's plausible range; check the unit")
    agec = str(age // 5 - 7)
    risk = ten_year_risk(version=version, coef=p["coefficients"][version], means=p["means"][sex][agec],
                         rates=p["baseline_rates"][sex][str(age)], female=p["sex_coding"][sex], age=age, **kw)
    return Result(f"globorisk_{version}_india", risk, None, f"India, baseline year {p['baseline_year']}",
                  {}, parameters_sha256())
