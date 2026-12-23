"""Published cardiovascular equations, reproduced exactly from cited tables (Phase 23, CR-05).

Mathematical reproduction only. A number returned here is NOT a clinical estimate for a person: personal use goes
through `assessment.assess_user`, which applies the model registry's approval, eligibility and release gates
first, and today returns no estimate for anyone (no model is approved).

Rules kept here:
* No coefficient is derived, adjusted or recalibrated by PreventVital. Values come from coefficients.json, which
  records the source table, retrieval and hash.
* No missing input is filled, and no population group is inferred: a caller must state the group explicitly.
* Out-of-eligibility inputs raise `NotApplicable`; impossible values raise `InvalidInput`. Neither is clamped.
* No confidence interval is produced: the sources publish point equations only.
* Deterministic: same inputs and coefficients give the same output on every run.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import limits

COEFFICIENTS_PATH = Path(__file__).with_name("coefficients.json")


class InvalidInput(ValueError):
    """An input is missing, non-numeric or physically impossible for the equation (e.g. log of zero)."""


class NotApplicable(ValueError):
    """The inputs fall outside the population or age range the equation was published for."""


@lru_cache(maxsize=1)
def coefficients() -> dict:
    return json.loads(COEFFICIENTS_PATH.read_text())


def coefficients_sha256() -> str:
    return hashlib.sha256(COEFFICIENTS_PATH.read_bytes()).hexdigest()


@dataclass(frozen=True)
class Result:
    model_id: str
    risk: float               # proportion in [0, 1], full precision
    linear_predictor: float | None   # sum of coefficient x term (None for year-by-year hazard models)
    reference: dict | str     # mean / baseline survival or country parameters actually used
    terms: dict               # every term value, for reproduction
    coefficients_sha256: str

    @property
    def risk_percent_1dp(self) -> float:
        return round(self.risk * 100, 1)

    def to_dict(self) -> dict:
        return {"model_id": self.model_id, "risk": self.risk, "risk_percent_1dp": self.risk_percent_1dp,
                "linear_predictor": self.linear_predictor, "reference": self.reference, "terms": self.terms,
                "coefficients_sha256": self.coefficients_sha256,
                "status": "mathematical_reproduction_not_a_clinical_estimate"}


def _pos(name: str, v) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise InvalidInput(f"{name} must be a finite number")
    if v <= 0:
        raise InvalidInput(f"{name} must be greater than zero")
    return float(v)


def _measured(name: str, v) -> float:
    """A measured input inside the shared limits table (AUD-04-002); anything else is refused, never clamped."""
    v = _pos(name, v)
    why = limits.problem(name, v)
    if why:
        raise InvalidInput(why)
    return v


def _flag(name: str, v) -> int:
    if not isinstance(v, bool):
        raise InvalidInput(f"{name} must be true or false (not inferred)")
    return int(v)


def _risk(s: float, lp: float, mean: float) -> float:
    return 1.0 - s ** math.exp(lp - mean)


PCE_GROUPS = ("white_female", "african_american_female", "white_male", "african_american_male")


def pce_2013(*, group: str, age: float, total_cholesterol_mg_dl: float, hdl_mg_dl: float, sbp_mmhg: float,
             bp_treated: bool, smoker: bool, diabetes: bool) -> Result:
    """2013 ACC/AHA Pooled Cohort Equations, 10-year hard ASCVD (Goff 2014, Table A).

    `group` must be stated; it is never inferred from other data. The source permits the non-Hispanic White
    equations for other populations only as expert opinion (Grade E); that choice is a clinical decision, not
    made here.
    """
    c = coefficients()["pce_2013"]
    if group not in PCE_GROUPS:
        raise InvalidInput(f"group must be one of {PCE_GROUPS}")
    elig = c["eligibility"]
    age = _pos("age", age)
    if not elig["age_min"] <= age < elig["age_max"] + 1:   # published range is in completed years
        raise NotApplicable(f"age {age:g} outside the published range {elig['age_min']}-{elig['age_max']}")
    k = c["groups"][group]
    tc, hdl = _measured("total_cholesterol_mg_dl", total_cholesterol_mg_dl), _measured("hdl_mg_dl", hdl_mg_dl)
    if hdl >= tc:   # HDL is a part of the total: one of the two has another unit or was typed wrongly
        raise InvalidInput("hdl_mg_dl must be lower than total_cholesterol_mg_dl; check the units")
    la, ltc, lhdl, lsbp = math.log(age), math.log(tc), math.log(hdl), math.log(_measured("sbp_mmhg", sbp_mmhg))
    trt, smk, dm = _flag("bp_treated", bp_treated), _flag("smoker", smoker), _flag("diabetes", diabetes)
    terms = {"ln_age": la, "ln_age_sq": la * la, "ln_tc": ltc, "ln_age_x_ln_tc": la * ltc, "ln_hdl": lhdl,
             "ln_age_x_ln_hdl": la * lhdl,
             "ln_sbp_treated": lsbp * trt, "ln_age_x_ln_sbp_treated": la * lsbp * trt,
             "ln_sbp_untreated": lsbp * (1 - trt), "ln_age_x_ln_sbp_untreated": la * lsbp * (1 - trt),
             "smoker": smk, "ln_age_x_smoker": la * smk, "diabetes": dm}
    lp = sum(k[t] * v for t, v in terms.items())
    return Result("pce_2013", _risk(k["s10"], lp, k["mean"]), lp, {"group": group, "mean": k["mean"],
                  "s10": k["s10"]}, terms, coefficients_sha256())


FRAMINGHAM_REFERENCE_SETS = ("framingham_original", "india_carrs_who2012", "india_icmr_who2012")


def framingham_bmi_2008(*, sex: str, age: float, bmi: float, sbp_mmhg: float, bp_treated: bool, smoker: bool,
                        diabetes: bool, reference_set: str = "framingham_original") -> Result:
    """Framingham 2008 office-based (BMI) general CVD model, coefficients as reprinted in Mansoori 2019 Table 1.

    `reference_set` selects the published reference score and baseline survival: the original Framingham values
    or the published urban-India recalibrations (CARRS or ICMR means with WHO 2012 survival). Those
    recalibrations were not validated against outcomes; PreventVital adds no correction of its own.
    Ages outside 30-74 are refused (`limits.FRAMINGHAM_AGE`, from the abstract of the 2008 paper). The other
    eligibility rules of the model are still unverified and the registry blocks personal use.
    """
    c = coefficients()["framingham_bmi_2008"]
    if sex not in ("male", "female"):
        raise InvalidInput("sex must be 'male' or 'female' (not inferred)")
    if reference_set not in FRAMINGHAM_REFERENCE_SETS:
        raise InvalidInput(f"reference_set must be one of {FRAMINGHAM_REFERENCE_SETS}")
    k, ref = c["coefficients"][sex], c["reference_sets"][reference_set]
    trt = _flag("bp_treated", bp_treated)
    age = _pos("age", age)
    lo, hi = limits.FRAMINGHAM_AGE
    if not lo <= age < hi + 1:   # completed years
        raise NotApplicable(f"age {age:g} outside the published range {lo}-{hi}")
    lsbp = math.log(_measured("sbp_mmhg", sbp_mmhg))
    terms = {"ln_age": math.log(age), "ln_bmi": math.log(_measured("bmi", bmi)),
             "ln_sbp_untreated": lsbp * (1 - trt), "ln_sbp_treated": lsbp * trt,
             "smoker": _flag("smoker", smoker), "diabetes": _flag("diabetes", diabetes)}
    lp = sum(k[t] * v for t, v in terms.items())
    x0, s0 = ref["x0"][sex], ref["s0"][sex]
    return Result(f"framingham_bmi_2008:{reference_set}", _risk(s0, lp, x0), lp,
                  {"reference_set": reference_set, "x0": x0, "s0": s0}, terms, coefficients_sha256())
