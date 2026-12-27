"""Old name, kept as a door: the emergency rules lives in medical_safety/emergency_rules.py since separation step SEP-2 (docs/architecture/MEDICAL_SAFETY_INTERFACE.md)."""
from medical_safety.emergency_rules import (  # noqa: F401
    EMERGENCY_NUMBER_INDIA,
    MENTAL_HEALTH_HELPLINE_INDIA,
    RULES,
    EmergencyDetector,
    EmergencyResult,
    spelling_variant,
)
