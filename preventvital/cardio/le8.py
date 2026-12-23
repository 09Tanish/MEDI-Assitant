"""AHA Life's Essential 8 (LE8) adult cardiovascular-health metrics, as published (Phase 23, CR-04).

Source: Lloyd-Jones DM et al. Life's Essential 8. Circulation 2022;146:e18-e43, Table 1 and notes
(PMID 35766027, PMC10503546; retrieved 2026-12-22, sha256 132035ec...ed3a). The point tables are transcribed;
the article text is not stored ([LEGAL] permission review outstanding).

LE8 measures cardiovascular HEALTH. It is not a disease-risk prediction model and produces no probability.
In PreventVital it is a candidate methodology for the Vital Score, recorded in the model registry as not approved;
nothing here is shown to users until that approval exists.

Rules kept here:
* A metric with missing input is reported as `missing`, never scored as 0 or filled with an average.
* The composite (unweighted mean of all eight metrics, per the source) is produced only when all eight exist.
* BMI < 18.5: the source defers points to clinician judgement, so the metric is `requires_clinician_judgement`.
* The source's alternative BMI scale for Asian or Pacific ancestry is available as a named variant; choosing it
  is a clinical methodology decision recorded in the registry, never inferred from the user's data.
* Inputs are in the units the source uses (mg/dL, mmHg, minutes, hours). No unit conversion happens here.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import limits

LE8_VERSION = "le8-2022-adult-1"
METRICS = ("diet", "physical_activity", "nicotine", "sleep", "bmi", "blood_lipids", "blood_glucose",
           "blood_pressure")
BMI_SCALES = ("standard", "asian_pacific_alternative")
CATEGORY_BANDS = ((80, "high"), (50, "moderate"), (0, "low"))  # source: 80-100 high, 50-79 moderate, 0-49 low


@dataclass
class Metric:
    metric: str
    status: str               # scored | missing | requires_clinician_judgement | invalid_input
    points: int | None = None
    detail: str = ""


@dataclass
class LE8Result:
    version: str
    bmi_scale: str
    metrics: list[Metric] = field(default_factory=list)
    composite: float | None = None
    category: str | None = None
    composite_status: str = "incomplete"

    def to_dict(self) -> dict:
        return {"version": self.version, "bmi_scale": self.bmi_scale, "composite": self.composite,
                "category": self.category, "composite_status": self.composite_status,
                "metrics": [m.__dict__ for m in self.metrics],
                "nature": "cardiovascular_health_construct_not_a_risk_prediction"}


def _num(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("not a number")
    return float(v)


def _refused(metric: str, **values) -> Metric | None:
    """`invalid_input` when a recorded value is outside the shared limits table (AUD-04-002)."""
    for name, v in values.items():
        why = None if v is None else limits.problem(name, v)
        if why:
            return Metric(metric, "invalid_input", detail=why)
    return None


def diet(mepa: int | None) -> Metric:
    """Individual scoring from the MEPA questionnaire (0-16 points)."""
    if mepa is None:
        return Metric("diet", "missing", detail="MEPA diet questionnaire not recorded")
    if not isinstance(mepa, int) or isinstance(mepa, bool) or not 0 <= mepa <= 16:
        return Metric("diet", "invalid_input", detail="MEPA score must be an integer 0-16")
    pts = 100 if mepa >= 15 else 80 if mepa >= 12 else 50 if mepa >= 8 else 25 if mepa >= 4 else 0
    return Metric("diet", "scored", pts, f"MEPA {mepa}")


def physical_activity(minutes_per_week) -> Metric:
    m = _num(minutes_per_week)
    if m is None:
        return Metric("physical_activity", "missing")
    if not 0 <= m <= 7 * 24 * 60:
        return Metric("physical_activity", "invalid_input")
    for lo, pts in ((150, 100), (120, 90), (90, 80), (60, 60), (30, 40), (1, 20)):
        if m >= lo:
            return Metric("physical_activity", "scored", pts)
    return Metric("physical_activity", "scored", 0)


NICOTINE_STATUSES = {"never": 100, "former_quit_5y_or_more": 75, "former_quit_1_to_5y": 50,
                     "former_quit_under_1y": 25, "current_inhaled_nds": 25, "current_smoker": 0}


def nicotine(status: str | None, lives_with_indoor_smoker: bool | None = None) -> Metric:
    if status is None:
        return Metric("nicotine", "missing")
    if status not in NICOTINE_STATUSES:
        return Metric("nicotine", "invalid_input", detail=f"status must be one of {sorted(NICOTINE_STATUSES)}")
    pts = NICOTINE_STATUSES[status]
    if lives_with_indoor_smoker is None:
        return Metric("nicotine", "missing", detail="household indoor-smoking exposure not recorded")
    if lives_with_indoor_smoker and pts > 0:
        pts = max(pts - 20, 0)
    return Metric("nicotine", "scored", pts)


def sleep(hours_per_night) -> Metric:
    h = _num(hours_per_night)
    if h is None:
        return Metric("sleep", "missing")
    if not 0 <= h <= 24:
        return Metric("sleep", "invalid_input")
    if 7 <= h < 9:
        pts = 100
    elif 9 <= h < 10:
        pts = 90
    elif 6 <= h < 7:
        pts = 70
    elif 5 <= h < 6 or h >= 10:
        pts = 40
    elif 4 <= h < 5:
        pts = 20
    else:
        pts = 0
    return Metric("sleep", "scored", pts)


def bmi(value, scale: str = "standard") -> Metric:
    b = _num(value)
    if b is None:
        return Metric("bmi", "missing")
    if bad := _refused("bmi", bmi=b):
        return bad
    if b < 18.5:
        return Metric("bmi", "requires_clinician_judgement",
                      detail="The source defers scoring of underweight BMI to clinician judgement.")
    if scale == "standard":
        pts = 100 if b < 25 else 70 if b < 30 else 30 if b < 35 else 15 if b < 40 else 0
    elif scale == "asian_pacific_alternative":
        pts = 100 if b < 23 else 75 if b < 25 else 50 if b < 30 else 25 if b < 35 else 0
    else:
        raise ValueError(f"bmi scale must be one of {BMI_SCALES}")
    return Metric("bmi", "scored", pts, f"scale={scale}")


def blood_lipids(non_hdl_mg_dl, drug_treated: bool | None) -> Metric:
    v = _num(non_hdl_mg_dl)
    if v is None:
        return Metric("blood_lipids", "missing")
    if drug_treated is None:
        return Metric("blood_lipids", "missing", detail="lipid-lowering treatment status not recorded")
    if bad := _refused("blood_lipids", non_hdl_mg_dl=v):
        return bad
    pts = 100 if v < 130 else 60 if v < 160 else 40 if v < 190 else 20 if v < 220 else 0
    if drug_treated:
        pts = max(pts - 20, 0)
    return Metric("blood_lipids", "scored", pts)


def blood_glucose(*, diabetes: bool | None, fasting_glucose_mg_dl=None, hba1c_pct=None) -> Metric:
    if diabetes is None:
        return Metric("blood_glucose", "missing", detail="diabetes history not recorded")
    fbg, a1c = _num(fasting_glucose_mg_dl), _num(hba1c_pct)
    if bad := _refused("blood_glucose", fasting_glucose_mg_dl=fbg, hba1c_pct=a1c):
        return bad
    if diabetes:
        if a1c is None:
            return Metric("blood_glucose", "missing", detail="HbA1c required when diabetes is reported")
        pts = 40 if a1c < 7 else 30 if a1c < 8 else 20 if a1c < 9 else 10 if a1c < 10 else 0
        return Metric("blood_glucose", "scored", pts)
    if fbg is None and a1c is None:
        return Metric("blood_glucose", "missing")
    # Without diabetes the source scores FBG "or" HbA1c; when both exist and disagree the lower score is used
    # only if a reviewed policy says so. Until then a disagreement is reported, not resolved.
    s_f = None if fbg is None else (100 if fbg < 100 else 60 if fbg <= 125 else None)
    s_a = None if a1c is None else (100 if a1c < 5.7 else 60 if a1c <= 6.4 else None)
    if (fbg is not None and s_f is None) or (a1c is not None and s_a is None):
        return Metric("blood_glucose", "requires_clinician_judgement",
                      detail="Value in the diabetes range without a reported diabetes history.")
    if s_f is not None and s_a is not None and s_f != s_a:
        return Metric("blood_glucose", "requires_clinician_judgement",
                      detail="Fasting glucose and HbA1c fall in different LE8 bands; not resolved automatically.")
    return Metric("blood_glucose", "scored", s_f if s_f is not None else s_a)


def blood_pressure(sbp, dbp, treated: bool | None) -> Metric:
    s, d = _num(sbp), _num(dbp)
    if s is None or d is None:
        return Metric("blood_pressure", "missing")
    if treated is None:
        return Metric("blood_pressure", "missing", detail="antihypertensive treatment status not recorded")
    if bad := _refused("blood_pressure", sbp_mmhg=s, dbp_mmhg=d):
        return bad
    if d >= s:
        return Metric("blood_pressure", "invalid_input", detail="dbp_mmhg must be lower than sbp_mmhg")
    if s >= 160 or d >= 100:
        pts = 0
    elif s >= 140 or d >= 90:
        pts = 25
    elif s >= 130 or d >= 80:
        pts = 50
    elif s >= 120:
        pts = 75
    else:
        pts = 100
    if treated:
        pts = max(pts - 20, 0)
    return Metric("blood_pressure", "scored", pts)


def score(inputs: dict, bmi_scale: str = "standard") -> LE8Result:
    """Score all eight metrics from an explicit input dict. Unknown keys are ignored; nothing is inferred."""
    if bmi_scale not in BMI_SCALES:
        raise ValueError(f"bmi scale must be one of {BMI_SCALES}")
    g = inputs.get
    ms = [diet(g("mepa_score")), physical_activity(g("activity_minutes_per_week")),
          nicotine(g("nicotine_status"), g("lives_with_indoor_smoker")), sleep(g("sleep_hours")),
          bmi(g("bmi"), bmi_scale), blood_lipids(g("non_hdl_mg_dl"), g("lipid_drug_treated")),
          blood_glucose(diabetes=g("diabetes"), fasting_glucose_mg_dl=g("fasting_glucose_mg_dl"),
                        hba1c_pct=g("hba1c_pct")),
          blood_pressure(g("sbp_mmhg"), g("dbp_mmhg"), g("bp_treated"))]
    res = LE8Result(LE8_VERSION, bmi_scale, ms)
    if all(m.status == "scored" for m in ms):
        res.composite = round(sum(m.points for m in ms) / 8, 2)
        res.category = next(lbl for lo, lbl in CATEGORY_BANDS if res.composite >= lo)
        res.composite_status = "complete"
    return res
