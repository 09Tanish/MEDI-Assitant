#!/usr/bin/env python3
"""
The image label, /api/ready, the source and the git tag name the same version and commit (AUD-07-005).

    python3 tools/check_release_identity.py --image preventvital:ci --ready ready.json --commit <sha>

A tag is not required: no version has been released. A tag on this commit must be named v<version>-<release>.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
from pathlib import Path

_spec = importlib.util.spec_from_file_location("pv_version", Path(__file__).resolve().parents[1] / "preventvital/version.py")
version = importlib.util.module_from_spec(_spec)      # without the package: this runs where nothing is installed
_spec.loader.exec_module(version)
LABELS = "org.opencontainers.image."


def problems(labels: dict, ready: dict, commit: str, tags: list[str]) -> list[str]:
    found = {
        "image label version": (labels.get(LABELS + "version"), version.LABEL),
        "image label revision": (labels.get(LABELS + "revision"), commit),
        "/api/ready version": (f"{ready.get('version')}-{ready.get('release')}", version.LABEL),
        "/api/ready commit": (ready.get("commit"), commit),
    }
    out = [f"{k} is {got!r}, expected {want!r}" for k, (got, want) in found.items() if got != want]
    return out + [f"tag {t!r} on this commit, expected 'v{version.LABEL}'" for t in tags if t != f"v{version.LABEL}"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", required=True)
    ap.add_argument("--ready", required=True)
    ap.add_argument("--commit", required=True)
    a = ap.parse_args(argv)
    labels = json.loads(subprocess.run(["docker", "inspect", "--format", "{{json .Config.Labels}}", a.image],
                                       check=True, capture_output=True, text=True).stdout)
    tags = subprocess.run(["git", "tag", "--points-at", a.commit], check=True, capture_output=True, text=True).stdout.split()
    bad = problems(labels, json.loads(Path(a.ready).read_text(encoding="utf-8")), a.commit, tags)
    print("\n".join(bad) or f"release identity: {version.LABEL} at {a.commit}, tag {tags[0] if tags else 'none'}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
