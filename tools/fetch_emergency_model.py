"""
Downloads the emergency model at its pinned revision and checks it (AUD-00-007). Standard library only.

    python tools/fetch_emergency_model.py [DIRECTORY]      default: models/emergency
    python tools/fetch_emergency_model.py --check [DIRECTORY]

The release image is built with it, and deploy/entrypoint.sh runs --check before the web server starts. A download that
does not match its checksum is deleted and the build fails.
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "preventvital" / "knowledge" / "emergency_model.json").read_text())


def problem(directory: Path) -> str | None:
    for name, f in SPEC["files"].items():
        p = directory / name
        if not p.is_file():
            return f"{name} is missing"
        if hashlib.sha256(p.read_bytes()).hexdigest() != f["sha256"]:
            return f"{name} does not match its checksum"
    return None


def main(argv: list[str]) -> int:
    check = "--check" in argv
    rest = [a for a in argv if a != "--check"]
    target = Path(rest[0]) if rest else ROOT / "models" / "emergency"
    if not check and problem(target):
        target.mkdir(parents=True, exist_ok=True)
        for name, f in SPEC["files"].items():
            with urllib.request.urlopen(f"{SPEC['base_url']}/{f['path']}", timeout=120) as r:  # noqa: S310 - fixed https URL
                data = r.read()
            if hashlib.sha256(data).hexdigest() != f["sha256"]:
                print(f"emergency model: {name} from the publisher does not match its checksum; nothing was kept")
                return 1
            (target / name).write_bytes(data)
    bad = problem(target)
    print(f"emergency model: {bad or 'OK'} ({target})")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
