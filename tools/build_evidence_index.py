"""Build docs/evaluation/evidence_index.json: which measured-evidence files exist, their checksums and the date each
was last committed to the repository (from git). The research dashboard (Phase 12, §19) shows these dates; nothing is
estimated. Run after committing new evaluation or scan results:  python tools/build_evidence_index.py [--check]
"""
from __future__ import annotations

import hashlib
import json
import subprocess  # nosec B404 - fixed git command, no shell
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "evaluation" / "evidence_index.json"
GLOBS = ["docs/evaluation/*.json", "docs/security/scan_results_*.json"]


def committed(path: str) -> str | None:
    r = subprocess.run(["git", "log", "-1", "--format=%cs", "--", path], cwd=ROOT, capture_output=True,  # nosec B603 B607
                       text=True, check=False)
    return r.stdout.strip() or None


def build() -> dict:
    files = []
    for pattern in GLOBS:
        for p in sorted(ROOT.glob(pattern)):
            rel = p.relative_to(ROOT).as_posix()
            if p == OUT:
                continue
            files.append({"path": rel, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                          "last_committed": committed(rel)})
    return {"note": "last_committed is the date the file was last committed to the repository, read from git. It is "
                    "not necessarily the date the measurement was run.", "files": files}


def main() -> int:
    data = build()
    text = json.dumps(data, indent=1, sort_keys=True) + "\n"
    if "--check" in sys.argv:
        old = json.loads(OUT.read_text()) if OUT.exists() else {}
        cur = {f["path"]: f["sha256"] for f in data["files"]}
        prev = {f["path"]: f["sha256"] for f in old.get("files", [])}
        if cur != prev:
            print("evidence_index.json is out of date: run python tools/build_evidence_index.py")
            return 1
        print("evidence index up to date")
        return 0
    OUT.write_text(text)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(data['files'])} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
