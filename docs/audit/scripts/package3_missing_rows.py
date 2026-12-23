"""Audit package 3: for every row the scan benchmark counts as missing, is its value on the review screen anyway?

The benchmark pairs rows by name, so a row read under a shortened or misread name counts as missing plus "not expected".

    PYTHONPATH=.:tools python docs/audit/scripts/package3_missing_rows.py DOCS_DIR RESULT.json OUT.json
"""
import json
import sys
from pathlib import Path

import evaluate_phase21 as E

docs, res, out = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), []
files = {(c["case_id"], c["variant"]): c["file"] for c in json.loads(Path("evaluation/ocr/manifest_v1.json").read_text())["cases"]}
for d in res["documents"]:
    if d.get("missing"):
        obs = E.run_v2((docs / files[(d["case"], d["variant"])]).read_bytes(), files[(d["case"], d["variant"])])["observations"]
        for name, value in d["missing_rows"]:
            hit = [o for o in obs if E.norm_val(o["value"]) == E.norm_val(value)]
            out.append({"case": d["case"], "printed": name, "value": value, "shown_as": [o["name"] for o in hit],
                        "flagged_for_review": all(o["needs_review"] for o in hit) if hit else None})
Path(sys.argv[3]).write_text(json.dumps({"rows": out, "value_shown": sum(bool(o["shown_as"]) for o in out),
                                         "value_lost": sum(not o["shown_as"] for o in out)}, indent=1) + "\n")
print(*out, sep="\n")
