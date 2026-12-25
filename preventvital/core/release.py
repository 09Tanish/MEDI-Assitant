"""
The one question "may this capability work now?" for packages below the assurance package (reading of reports, the worker).
`assurance/access.py` gives the answer. Without it, production is closed.
"""
from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from .environment import is_production

LABS = "lab_report_extraction"
_answer: Callable[[Session, dict, str], str | None] | None = None


def answered_by(fn: Callable[[Session, dict, str], str | None]) -> Callable[[Session, dict, str], str | None]:
    global _answer
    _answer = fn
    return fn


def capability_problem(s: Session, cfg: dict, capability: str) -> str | None:
    if _answer is None:
        return "release_status_unavailable" if is_production(cfg) else None
    return _answer(s, cfg, capability)
