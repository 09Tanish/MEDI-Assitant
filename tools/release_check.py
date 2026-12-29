#!/usr/bin/env python3
"""
May this application be released? (SEP-6)

    python tools/release_check.py medibot --commit <sha>        # exit code 1 and the reasons while it may not

Reads governance/release_eligibility.json and the draft of the intended use. An authorization counts for one application, one
version and one commit, and only while its list of open blockers is empty. It publishes nothing and changes nothing. The
release gates in the running program are separate and stay closed whatever this prints.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from preventvital import version  # noqa: E402

INTENDED_USE = {"preventvital": "governance/intended_use.json", "medibot": "governance/intended_use_medibot.json"}
NEEDED = ("authorized_by", "date", "version", "commit", "evidence_ref")


def reasons(application: str, commit: str, record: dict, intended_use: dict) -> list[str]:
    """Empty only when this application, in this version, at this commit, may be released."""
    entry = record["applications"].get(application)
    if entry is None or application not in version.RELEASES:
        return [f"{application}: no release list of its own"]
    out = [f"open: {b['id']} {b['text']}" for b in entry["open_blockers"]]
    if entry["version"] != version.label(application) or entry["tag"] != version.tag(application):
        out.append("the list names another version than the source")
    if intended_use.get("application") != application or intended_use.get("status") != "approved":
        out.append("the intended use of this application is not approved")
    a = entry.get("authorization")
    if not isinstance(a, dict) or any(not str(a.get(k) or "").strip() for k in NEEDED):
        out.append("no written authorization for this application")
    elif a["version"] != entry["version"] or a["commit"] != commit:
        out.append("the authorization is for another version or commit")
    if entry["state"] != "eligible":
        out.append(f"state: {entry['state']}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("application", choices=sorted(INTENDED_USE))
    ap.add_argument("--commit", required=True)
    a = ap.parse_args(argv)
    found = reasons(a.application, a.commit, json.loads((ROOT / "governance/release_eligibility.json").read_text(encoding="utf-8")),
                    json.loads((ROOT / INTENDED_USE[a.application]).read_text(encoding="utf-8")))
    print("\n".join([f"{a.application} {version.label(a.application)}: " + ("may not be released" if found else "eligible"), *found]))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
