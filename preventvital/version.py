"""Release identifier of this build (Phase 13: versioned R1 research MVP release candidate). The only place that names it.

A release candidate is not a release: R1 acceptance is recorded in docs/quality/R1_RELEASE_ACCEPTANCE.md. The repository
owner decides the name. tools/check_release_identity.py compares it with the image label, /api/ready and the git tag.
"""
from __future__ import annotations

import os
import re

VERSION = "0.13.0"
RELEASE = "R1-rc.1"
LABEL = f"{VERSION}-{RELEASE}"


def commit(environ=os.environ) -> str | None:
    """The commit this build was made from: set by the image build, or by Render at run time. None when unknown."""
    for name in ("PREVENTVITAL_COMMIT", "RENDER_GIT_COMMIT"):
        value = environ.get(name, "").strip().lower()
        if re.fullmatch(r"[0-9a-f]{40}", value):
            return value
    return None
