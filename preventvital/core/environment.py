"""Which kind of installation this is. Every production-only rule asks here."""
from __future__ import annotations


def is_production(cfg: dict) -> bool:
    return cfg["ENV_NAME"] == "production"
