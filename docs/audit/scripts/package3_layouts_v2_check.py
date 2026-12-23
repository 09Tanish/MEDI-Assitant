"""Strict reading of the second layout set: is any expected value gone without a trace?

    PYTHONPATH=. python docs/audit/scripts/package3_layouts_v2_check.py OUT.json

In the first run "warned" was true for 28 of 28 reports, but the note at the foot of every page ("Repeat after 3 months")
was listed too, so a report could count as warned for the wrong reason. Here each expected value must be found: in a row on
the review screen (under its own name, or under another name AND flagged), on a listed line, or in a refused report.
"""
import concurrent.futures as cf
import json
import re
import sys
from pathlib import Path

sys.path[:0] = [".", "docs/audit/scripts"]
import package3_layouts_v2 as W  # noqa: E402
from package3_layouts import key, name_key, same_name  # noqa: E402

V1 = W.V1


def one(arg) -> dict:
    n, (doc_id, lay, rows) = arg
    from preventvital.config import BaseConfig
    from preventvital.labs.docintel.pipeline import analyse_document
    from preventvital.labs.textract import ExtractionFailed
    cfg = {**V1.CFG, **{k: getattr(BaseConfig, k) for k in ("LAB_OCR_ENGINE", "LAB_PREPROCESS_SCAN", "LAB_PREPROCESS_PHOTO")}}
    data, kind = V1.render(lay, rows, n)
    try:
        res = analyse_document(data, "pdf" if kind == "pdf" else "image", cfg)
    except ExtractionFailed as exc:
        return {"id": doc_id, "refused": exc.code, "values": {"refused": len(rows)}, "needless_lines": 0, "gone": []}
    obs = [(name_key(r.raw.printed_name), key(r.raw.value_text), bool(ev.get("needs_review")))
           for r, ev in zip(res.extraction.observations, res.evidence)]
    lines = [x["text"] for x in (res.analysis.get("unread_lines") or {}).get("lines") or []]
    has = lambda r, t: re.search(r"(?<![\d.])" + re.escape(r["value"]) + r"(?![\d]|\.\d)", t) is not None   # noqa: E731
    count, gone = {}, []
    for r in rows:
        if any(v == key(r["value"]) and same_name(name_key(r["name"]), n) for n, v, _ in obs):
            k = "read"
        elif any(has(r, t) for t in lines):
            k = "on a listed line"
        elif any(v == key(r["value"]) and flagged for _, v, flagged in obs):
            k = "shown under another name, flagged"
        elif any(same_name(name_key(r["name"]), n) and flagged for n, _, flagged in obs):
            k = "shown with another value, flagged"
        else:
            k = "gone"
            gone.append([r["name"], r["value"]])
        count[k] = count.get(k, 0) + 1
    return {"id": doc_id, "refused": None, "values": count, "gone": gone,
            "needless_lines": sum(not any(has(r, t) for r in rows) for t in lines)}


if __name__ == "__main__":
    with cf.ProcessPoolExecutor(4) as ex:
        out = list(ex.map(one, enumerate(W.DOCS)))
    tot = {}
    for d in out:
        for k, v in d["values"].items():
            tot[k] = tot.get(k, 0) + v
    unread = [d for d in out if set(d["values"]) != {"read"}]
    res = {"values": tot, "reports": len(out), "reports_with_a_value_not_read": len(unread),
           "of_these_with_every_value_traceable": sum(not d["gone"] for d in unread),
           "needless_lines": sum(d["needless_lines"] for d in out), "documents": out}
    Path(sys.argv[1]).write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "documents"}, indent=1))
    print([(d["id"], d["gone"]) for d in out if d["gone"]])
