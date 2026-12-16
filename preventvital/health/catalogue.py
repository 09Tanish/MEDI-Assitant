"""
Measurement and questionnaire catalogue (PR 9).

Everything a user can record is declared here: measurement kinds, their components, accepted units and exact
unit conversions, recording methods, context fields, lifestyle questions, medical and family history fields.

ENTRY LIMITS ARE NOT CLINICAL THRESHOLDS. `entry_limits` only reject values that are physically implausible
for a typed entry (for example a weight of 7000 kg from a slipped key). They classify nothing as normal or abnormal,
trigger nothing, and are deliberately wide. Rare real values outside them cannot be entered; that limitation is
documented in docs/clinical/VITAL_SIGNS_AND_LIFESTYLE_DATA.md and the limits need clinical review [CLINICAL].
No value in this module says whether a measurement is healthy, high, low, normal or abnormal.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

CATALOGUE_VERSION = "health-catalogue-1.0.0"

SOURCE_KINDS = ("self_reported", "device_imported", "clinician_recorded")
CONFIRMATION = ("user_confirmed", "pending_confirmation")
SETTINGS = ("home", "clinic_or_hospital", "pharmacy", "workplace", "other", "unknown")


@dataclass(frozen=True)
class Component:
    key: str
    label: str
    canonical_unit: str
    units: dict[str, tuple[Decimal, Decimal]]  # unit -> (multiplier, offset): canonical = value * m + offset
    entry_limits: tuple[Decimal, Decimal]       # canonical unit, inclusive; typing-error guard only
    places: int                                  # decimal places kept in the canonical value


@dataclass(frozen=True)
class MeasurementKind:
    key: str
    label: str
    components: tuple[Component, ...]
    methods: tuple[str, ...]
    context: dict[str, tuple[str, ...]] = field(default_factory=dict)  # field -> allowed values
    context_ints: dict[str, tuple[int, int]] = field(default_factory=dict)  # field -> inclusive bounds


D = Decimal
ONE, ZERO = D(1), D(0)
# Exact conversion factors (definitions, not approximations, except kPa->mmHg, which is 760/101.325).
MMHG_PER_KPA = D(760) / D("101.325")
KG_PER_LB = D("0.45359237")
CM_PER_IN = D("2.54")
F_TO_C = (D(5) / D(9), D(-32) * D(5) / D(9))

_BP_UNITS = {"mmHg": (ONE, ZERO), "kPa": (MMHG_PER_KPA, ZERO)}
_LEN_UNITS = {"cm": (ONE, ZERO), "m": (D(100), ZERO), "in": (CM_PER_IN, ZERO)}

KINDS: dict[str, MeasurementKind] = {k.key: k for k in (
    MeasurementKind(
        "blood_pressure", "Blood pressure",
        (Component("systolic", "Systolic", "mmHg", _BP_UNITS, (D(40), D(300)), 0),
         Component("diastolic", "Diastolic", "mmHg", _BP_UNITS, (D(20), D(200)), 0)),
        ("automated_upper_arm", "automated_wrist", "manual_auscultatory", "unknown"),
        {"position": ("sitting", "standing", "lying", "unknown"), "arm": ("left", "right", "unknown"),
         "setting": SETTINGS},
        {"rested_minutes": (0, 240)},
    ),
    MeasurementKind(
        "heart_rate", "Resting heart rate",
        (Component("value", "Heart rate", "/min", {"/min": (ONE, ZERO)}, (D(20), D(300)), 0),),
        ("blood_pressure_monitor", "pulse_oximeter", "wearable", "manual_pulse_count", "unknown"),
        {"position": ("sitting", "standing", "lying", "unknown"), "setting": SETTINGS},
        {"rested_minutes": (0, 240)},
    ),
    MeasurementKind(
        "respiratory_rate", "Respiratory rate",
        (Component("value", "Breaths per minute", "/min", {"/min": (ONE, ZERO)}, (D(4), D(80)), 0),),
        ("manual_count", "device", "unknown"),
        {"setting": SETTINGS},
    ),
    MeasurementKind(
        "oxygen_saturation", "Oxygen saturation (SpO2)",
        (Component("value", "SpO2", "%", {"%": (ONE, ZERO)}, (D(50), D(100)), 0),),
        ("fingertip_pulse_oximeter", "wearable", "unknown"),
        {"setting": SETTINGS, "supplemental_oxygen": ("no", "yes", "unknown")},
    ),
    MeasurementKind(
        "body_temperature", "Body temperature",
        (Component("value", "Temperature", "Cel", {"Cel": (ONE, ZERO), "degF": F_TO_C}, (D(30), D(45)), 1),),
        ("oral", "axillary", "tympanic", "forehead", "unknown"),
        {"setting": SETTINGS},
    ),
    MeasurementKind(
        "height", "Height",
        (Component("value", "Height", "cm", _LEN_UNITS, (D(40), D(250)), 1),),
        ("measured", "self_estimate", "unknown"),
        {"setting": SETTINGS},
    ),
    MeasurementKind(
        "weight", "Weight",
        (Component("value", "Weight", "kg", {"kg": (ONE, ZERO), "lb": (KG_PER_LB, ZERO)}, (D(2), D(400)), 1),),
        ("scale", "self_estimate", "unknown"),
        {"setting": SETTINGS, "clothing": ("light", "normal", "unknown")},
    ),
    MeasurementKind(
        "waist_circumference", "Waist circumference",
        (Component("value", "Waist", "cm", {"cm": (ONE, ZERO), "in": (CM_PER_IN, ZERO)}, (D(30), D(250)), 1),),
        ("tape_measure", "unknown"),
        {"setting": SETTINGS},
    ),
)}

# ------------------------------------------------------------------------------------------------ lifestyle
# Each field: ("int"|"decimal", lo, hi) | ("enum", values) | ("enums", values) for a list | ("text", max_len).
# These are questions the user answers in their own terms. No answer is scored, weighted or turned into a label.
_STATUS = ("never", "former", "current", "prefer_not_to_say")
LIFESTYLE: dict[str, dict[str, tuple]] = {
    "physical_activity": {
        "moderate_minutes_per_week": ("int", 0, 10080),
        "vigorous_minutes_per_week": ("int", 0, 10080),
        "muscle_strengthening_days_per_week": ("int", 0, 7),
        "activity_types": ("enums", ("walking", "cycling", "running", "yoga", "sport", "gym",
                                     "housework_or_manual_work", "dance", "swimming", "other")),
        "steps_per_day": ("int", 0, 100000),
        "note": ("text", 200),
    },
    "sedentary": {
        "sitting_hours_per_day": ("decimal", 0, 24),
        "screen_hours_per_day": ("decimal", 0, 24),
        "note": ("text", 200),
    },
    "sleep": {
        "duration_hours": ("decimal", 0, 24),
        "quality": ("enum", ("very_good", "fairly_good", "fairly_bad", "very_bad", "prefer_not_to_say")),
        "note": ("text", 200),
    },
    "diet": {
        "eating_pattern": ("enum", ("vegetarian", "eggetarian", "non_vegetarian", "vegan", "other",
                                    "prefer_not_to_say")),
        "fruit_servings_per_day": ("decimal", 0, 20),
        "vegetable_servings_per_day": ("decimal", 0, 20),
        "fried_or_packaged_snacks_per_week": ("int", 0, 100),
        "sugary_drinks_per_week": ("int", 0, 100),
        "adds_salt_at_table": ("enum", ("never", "sometimes", "often", "always", "prefer_not_to_say")),
        "meals_from_outside_per_week": ("int", 0, 50),
        "note": ("text", 200),
    },
    "tobacco": {
        "status": ("enum", _STATUS),
        "products": ("enums", ("cigarette", "bidi", "hookah", "cigar", "e_cigarette", "other")),
        "amount_per_day": ("int", 0, 200),
        "quit_year": ("int", 1900, 2100),
        "note": ("text", 200),
    },
    "smokeless_tobacco": {
        "status": ("enum", _STATUS),
        "products": ("enums", ("gutkha", "khaini", "paan_with_tobacco", "zarda", "mawa", "mishri", "snuff", "other")),
        "times_per_day": ("int", 0, 100),
        "quit_year": ("int", 1900, 2100),
        "note": ("text", 200),
    },
    "alcohol": {
        "status": ("enum", _STATUS),
        "drinking_days_per_week": ("int", 0, 7),
        "drinks_per_drinking_day": ("decimal", 0, 50),  # as the user counts a "drink"; never converted
        "note": ("text", 200),
    },
    "stress": {
        "level": ("enum", ("none", "low", "moderate", "high", "very_high", "prefer_not_to_say")),
        "main_sources": ("enums", ("work", "studies", "finances", "family", "health", "relationships", "other")),
        "note": ("text", 200),
    },
}
LIFESTYLE_NOTICE = ("Your answers are stored as you gave them. PreventVital does not score them, rate your "
                    "lifestyle, or infer any illness from them.")

# ----------------------------------------------------------------------------------------- medical history
_YNU = ("yes", "no", "unsure")
_CONDITION = {
    "name": ("text", 120),
    "diagnosed_by_clinician": ("enum", _YNU),
    "year_diagnosed": ("int", 1900, 2100),
    "status": ("enum", ("current", "past", "unsure")),
    "note": ("text", 200),
}
HISTORY: dict[str, dict[str, tuple]] = {
    "condition": _CONDITION,
    "cardiovascular": _CONDITION,
    "hypertension": {k: v for k, v in _CONDITION.items() if k != "name"},
    "diabetes": {**{k: v for k, v in _CONDITION.items() if k != "name"},
                 "diabetes_type": ("enum", ("type_1", "type_2", "gestational", "other", "unsure"))},
    "medication": {
        "name": ("text", 120),
        "reason": ("text", 120),
        "prescribed_by_clinician": ("enum", _YNU),
        "still_taking": ("enum", _YNU),
        "note": ("text", 200),
    },
    "cardiac_event": {
        "event_type": ("enum", ("heart_attack", "cardiac_arrest", "stroke", "transient_ischaemic_attack",
                                "heart_failure_admission", "heart_rhythm_problem", "stent_or_bypass", "other")),
        "year": ("int", 1900, 2100),
        "note": ("text", 200),
    },
    "allergy": {
        "substance": ("text", 120),
        "reaction": ("text", 120),
        "severity_as_reported": ("enum", ("mild", "moderate", "severe", "unsure")),
        "note": ("text", 200),
    },
}
HISTORY_REQUIRED = {"condition": "name", "cardiovascular": "name", "medication": "name",
                    "cardiac_event": "event_type", "allergy": "substance"}
HISTORY_LABEL = "Reported by you. Not verified by PreventVital or a clinician."

FAMILY_RELATIVES = ("mother", "father", "sister", "brother", "daughter", "son", "maternal_grandparent",
                    "paternal_grandparent", "maternal_aunt_or_uncle", "paternal_aunt_or_uncle", "other")
FAMILY_CONDITIONS = ("coronary_heart_disease_or_heart_attack", "stroke", "sudden_cardiac_death",
                     "inherited_heart_condition", "high_blood_pressure", "diabetes", "high_cholesterol",
                     "kidney_disease", "cancer", "other")
FAMILY: dict[str, tuple] = {
    "relative": ("enum", FAMILY_RELATIVES),
    "condition": ("enum", FAMILY_CONDITIONS),
    "condition_other": ("text", 80),
    "age_at_onset": ("int", 0, 120),
    "diagnosed_by_clinician": ("enum", _YNU),
    "note": ("text", 200),
}
# The user's own answer to a direct question. PreventVital does NOT decide what counts as "premature" (published
# definitions use sex-specific age cut-offs that are not approved here) [CLINICAL].
PREMATURE_CVD_QUESTION = ("Has a parent, brother or sister been told by a doctor that they had heart disease or a "
                          "stroke at a young age?")
PREMATURE_CVD_ANSWERS = ("yes", "no", "unsure", "prefer_not_to_say")

# ----------------------------------------------------------------------------------------------- goals
GOAL_CATEGORIES = ("physical_activity", "sedentary", "sleep", "diet", "tobacco", "smokeless_tobacco", "alcohol",
                   "stress", "weight", "measurement_tracking", "custom")
# Metrics a goal may track automatically. Blood pressure, heart rate and SpO2 targets are deliberately NOT
# offered: treatment targets are a decision for the user's clinician. A user can still track how often they measure.
GOAL_METRICS: dict[str, tuple[str, str]] = {
    "weight": ("weight", "kg"),
    "waist_circumference": ("waist_circumference", "cm"),
    "sleep_duration_hours": ("sleep", "h"),
    "moderate_minutes_per_week": ("physical_activity", "min/wk"),
    "vigorous_minutes_per_week": ("physical_activity", "min/wk"),
    "steps_per_day": ("physical_activity", "steps/d"),
    "sitting_hours_per_day": ("sedentary", "h/d"),
    "readings_per_week": ("measurement_tracking", "readings/wk"),
}
GOAL_STATUSES = ("active", "completed", "stopped")
