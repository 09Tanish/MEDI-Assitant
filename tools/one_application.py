#!/usr/bin/env python3
"""
Removes from a copy of the source what belongs to the other application (SEP-6; used by the Dockerfile only).

    python tools/one_application.py medibot        # in the copy: deletes files
    python tools/one_application.py medibot --list

Owners come from governance/applications.json. The Python packages in preventvital/ and chatbot/ stay in both images: the two
applications share one database with one description of its tables, and PreventVital ends old chats. Their addresses are not
served (preventvital_app.py, medibot_app.py). The entries of MediBot stay too: the shared emergency decision reads names of
medicines and warning signs from them. It refuses to delete in a Git checkout.
"""
from __future__ import annotations

import argparse
import json
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APPLICATIONS = ("preventvital", "medibot")
KEPT = ("preventvital/*", "chatbot/*", "docs/*", "database/medical_knowledge.json")
JOINT_START = ("app.py",)      # starts both


def foreign(application: str, root: Path = ROOT) -> list[str]:
    rules = json.loads((root / "governance" / "applications.json").read_text(encoding="utf-8"))["files"]
    other = next(a for a in APPLICATIONS if a != application)
    out = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        name = path.relative_to(root).as_posix()
        if name in JOINT_START or (not any(fnmatch(name, k) for k in KEPT)
                                   and next((who for pattern, who in rules if fnmatch(name, pattern)), None) == other):
            out.append(name)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("application", choices=APPLICATIONS)
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    if not a.list and (ROOT / ".git").exists():
        raise SystemExit("this is a Git checkout: nothing was deleted (use --list to see the files)")
    names = foreign(a.application)
    for name in names:
        if a.list:
            print(name)
        else:
            (ROOT / name).unlink()
    if not a.list:         # and the folders that are empty now
        for folder in sorted((p for p in ROOT.rglob("*") if p.is_dir()), reverse=True):
            if not any(folder.iterdir()):
                folder.rmdir()
    print(f"{a.application}: {len(names)} files of the other application {'found' if a.list else 'removed'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
