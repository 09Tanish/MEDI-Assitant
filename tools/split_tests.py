#!/usr/bin/env python3
"""
Divides the test files over parallel CI jobs (audit package 4, AUD-01-012).

    python -m pytest -q $(python tools/split_tests.py 1/3)

Every file is in exactly one part (tests/assurance/test_ci_workflow.py). tests/durations.json holds seconds measured
per file in a full run; it only balances the parts. A new file needs no entry.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SECONDS = 10


def files() -> list[str]:
    return sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").rglob("test_*.py"))


def split(of: int) -> list[list[str]]:
    """Longest file first, always to the part with the least work so far."""
    seconds = json.loads((ROOT / "tests" / "durations.json").read_text(encoding="utf-8"))
    parts: list[list[str]] = [[] for _ in range(of)]
    load = [0] * of
    for f in sorted(files(), key=lambda f: (-seconds.get(f, DEFAULT_SECONDS), f)):
        i = load.index(min(load))
        parts[i].append(f)
        load[i] += seconds.get(f, DEFAULT_SECONDS)
    return [sorted(p) for p in parts]


def main(argv: list[str]) -> int:
    part, of = (int(x) for x in argv[0].split("/"))
    if not 1 <= part <= of:
        raise SystemExit("usage: split_tests.py 1/N ... N/N")
    print("\n".join(split(of)[part - 1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
