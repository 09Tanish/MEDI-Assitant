"""Release identifiers (Phase 13; one per application since SEP-6). The only place that names them.

A release candidate is not a release: R1 acceptance is recorded in docs/quality/R1_RELEASE_ACCEPTANCE.md. The repository
owner decides the names. tools/check_release_identity.py compares them with the image label, /api/ready and the git tag.
Standard library only: the check loads this file where nothing is installed.
"""
from __future__ import annotations

import os
import re

#: Both applications begin with the number they had together; from here on each has its own.
RELEASES = {"preventvital": ("0.13.0", "R1-rc.1"), "medibot": ("0.13.0", "R1-rc.1")}


def of(application: str) -> tuple[str, str]:
    """Version and release name. The joint start is a development form of PreventVital's server and shows its number."""
    return RELEASES["medibot" if application == "medibot" else "preventvital"]


def label(application: str) -> str:
    return "-".join(of(application))


def tag(application: str) -> str:
    """A tag names its application: preventvital-v1.2.3 or medibot-v1.2.3, never v1.2.3."""
    if application not in RELEASES:
        raise ValueError("only one application at a time can be released")
    return f"{application}-v{label(application)}"


def commit(environ=os.environ) -> str | None:
    """The commit this build was made from: set by the image build, or by Render at run time. None when unknown."""
    for name in ("PREVENTVITAL_COMMIT", "RENDER_GIT_COMMIT"):
        value = environ.get(name, "").strip().lower()
        if re.fullmatch(r"[0-9a-f]{40}", value):
            return value
    return None
