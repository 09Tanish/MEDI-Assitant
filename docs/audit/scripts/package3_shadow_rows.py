"""What happened to the rows counted as not read in package3_shadows_after.json? (the frozen script pairs by name AND value)

    PYTHONPATH=. python docs/audit/scripts/package3_shadow_rows.py OUT.json
"""
import concurrent.futures as cf
import json
import sys
from pathlib import Path

sys.path[:0] = [".", "tools", "docs/audit/scripts"]
import package3_shadows as P  # noqa: E402
from package3_layouts import key, name_key, same_name  # noqa: E402


def one(a) -> list[dict]:
    import evaluate_phase21 as E
    data, rows = P.photo(*a)
    o = E.run_v2(data, "x.jpg")
    lines = [x["text"] for x in ((o.get("analysis") or {}).get("unread_lines") or {}).get("lines") or []]
    out = []
    for r in rows:
        if any(key(x["value"]) == key(r["value"]) and same_name(name_key(r["name"]), name_key(x["name"])) for x in o["observations"]):
            continue
        by_value = next((x for x in o["observations"] if key(x["value"]) == key(r["value"])), None)
        by_name = next((x for x in o["observations"] if same_name(name_key(r["name"]), name_key(x["name"]))), None)
        x = by_value or by_name
        out.append({"photo": list(a[1:]), "expected": [r["name"], r["value"]], "shown_as": x and [x["name"], x["value"]],
                    "flagged": bool(x and x["needs_review"]), "listed_as_unread": any(r["value"] in t for t in lines),
                    "what": "value right, name misread" if by_value else "value misread" if by_name else "not shown"})
    return out


if __name__ == "__main__":
    with cf.ProcessPoolExecutor(4) as ex:
        res = [d for g in ex.map(one, P.TEST) for d in g]
    Path(sys.argv[1]).write_text(json.dumps(res, indent=1) + "\n")
    for d in res:
        print(d["what"], "| flagged" if d["flagged"] else "| NOT FLAGGED", d["expected"], "->", d["shown_as"])
