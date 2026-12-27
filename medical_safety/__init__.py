"""Shared medical safety of PreventVital and MediBot. It imports neither application (docs/architecture/MEDICAL_SAFETY_INTERFACE.md)."""
from .emergency_rules import EMERGENCY_NUMBER_INDIA, MENTAL_HEALTH_HELPLINE_INDIA, EmergencyResult  # noqa: F401
from .part import SafetyPart, safety_of  # noqa: F401
