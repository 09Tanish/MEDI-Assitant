#!/usr/bin/env python3
"""
Divides the test files over parallel CI jobs (audit package 4, AUD-01-012), and names the group of each (SEP-6).

    python -m pytest -q $(python tools/split_tests.py 1/3)
    python -m pytest -q $(python tools/split_tests.py --group medibot)      # medibot | preventvital | shared | joint
    python tools/split_tests.py 1/3 --base <commit>      # what the change since that commit needs

Every file is in exactly one part (tests/assurance/test_ci_workflow.py). tests/durations.json holds seconds measured
per file in a full run; it only balances the parts. A new file needs no entry.

What a change needs: **everything**, with one exception. A change of nothing but MediBot's own files leaves out the tests that
are PreventVital's alone. The other way round nothing is left out: MediBot loads the table definitions in preventvital/, and
its own tests take seconds. A push, a request into main, an unknown file and any doubt mean everything.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SECONDS = 10


def files() -> list[str]:
    return sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").rglob("test_*.py"))


GROUPS = ("medibot", "preventvital", "shared", "joint")
#: MediBot's own, but the other application uses them.
USED_BY_BOTH = ("preventvital/*", "database/*")


def owner(name: str) -> str | None:
    rules = json.loads((ROOT / "governance" / "applications.json").read_text(encoding="utf-8"))["files"]
    return next((who for pattern, who in rules if fnmatch(name, pattern)), None)


def group(name: str) -> list[str]:
    return [f for f in files() if owner(f) == name]


def needed(changed: list[str] | None) -> list[str]:
    """Test files for a change. None or an empty list: nobody knows what changed, so everything."""
    alone = bool(changed) and all(owner(f) == "medibot" and not any(fnmatch(f, u) for u in USED_BY_BOTH) for f in changed or [])
    return [f for f in files() if not (alone and owner(f) == "preventvital")]


def changed_since(base: str) -> list[str] | None:
    try:
        run = subprocess.run(["git", "diff", "--name-only", "--no-renames", base, "HEAD", "--"], cwd=ROOT, capture_output=True,
                             text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return run.stdout.splitlines()


def split(of: int, chosen: list[str] | None = None) -> list[list[str]]:
    """Longest file first, always to the part with the least work so far."""
    seconds = json.loads((ROOT / "tests" / "durations.json").read_text(encoding="utf-8"))
    parts: list[list[str]] = [[] for _ in range(of)]
    load = [0] * of
    for f in sorted(files() if chosen is None else chosen, key=lambda f: (-seconds.get(f, DEFAULT_SECONDS), f)):
        i = load.index(min(load))
        parts[i].append(f)
        load[i] += seconds.get(f, DEFAULT_SECONDS)
    return [sorted(p) for p in parts]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("part", nargs="?", default="1/1")
    ap.add_argument("--group", choices=GROUPS)
    ap.add_argument("--base", default="")
    a = ap.parse_args(argv)
    part, of = (int(x) for x in a.part.split("/"))
    if not 1 <= part <= of:
        raise SystemExit("usage: split_tests.py 1/N ... N/N")
    chosen = group(a.group) if a.group else needed(changed_since(a.base)) if a.base else files()
    print("\n".join(split(of, chosen)[part - 1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
