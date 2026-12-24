#!/usr/bin/env python3
"""
Type check that can only get better (audit package 4, AUD-01-009).

    python tools/type_check.py            fails on every finding above the recorded number of its file and kind
    python tools/type_check.py --update   records fewer findings after some were fixed; refuses to record more

governance/type_findings.json holds the findings that existed when the check was introduced. They are listed, not
reviewed one by one: a recorded finding is not a statement that the code is right.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "governance" / "type_findings.json"
_FINDING = re.compile(r"^(?P<file>[^:]+):\d+: error: .*\[(?P<kind>[a-z-]+)\]$")


def count(output: str) -> Counter:
    return Counter((m["file"], m["kind"]) for m in map(_FINDING.match, output.splitlines()) if m)


def worse(now: Counter, recorded: dict) -> list[str]:
    """Findings that the record does not cover. A file without an entry must have none."""
    return [f"{f}: {n} [{k}], recorded {recorded.get(f, {}).get(k, 0)}" for (f, k), n in sorted(now.items())
            if n > recorded.get(f, {}).get(k, 0)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--update", action="store_true")
    args = ap.parse_args(argv)
    run = subprocess.run([sys.executable, "-m", "mypy", "--no-error-summary"], cwd=ROOT, capture_output=True, text=True)
    if run.returncode not in (0, 1):      # 2: mypy itself failed, which must never look like a clean result
        print(run.stdout + run.stderr)
        return 2
    now = count(run.stdout)
    if run.returncode == 1 and not now:
        print("mypy reported a problem that this script cannot read:\n" + run.stdout)
        return 2
    recorded = json.loads(RECORD.read_text(encoding="utf-8"))["findings"]
    new, before = worse(now, recorded), sum(sum(v.values()) for v in recorded.values())
    if new:
        files = {line.split(":", 1)[0] for line in new}
        print("\n".join(x for x in run.stdout.splitlines() if x.split(":", 1)[0] in files))
        print("NEW TYPE FINDINGS\n" + "\n".join(new))
        return 1
    if args.update:
        out: dict[str, dict[str, int]] = {}
        for (f, k), n in sorted(now.items()):
            out.setdefault(f, {})[k] = n
        doc = json.loads(RECORD.read_text(encoding="utf-8"))
        RECORD.write_text(json.dumps({**doc, "findings": out}, indent=1) + "\n", encoding="utf-8")
    print(f"type check: OK, no new finding ({now.total()} known, {before} recorded)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
