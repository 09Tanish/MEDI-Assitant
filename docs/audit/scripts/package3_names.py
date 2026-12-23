"""Audit package 3 (AUD-03-003): laboratory test names as published by laboratories, matched by the catalogue.

    python docs/audit/scripts/package3_names.py freeze LIST.json      record the SHA-256 of the names in the list
    PYTHONPATH=<code tree> python docs/audit/scripts/package3_names.py run LIST.json OUT.json

The names are the titles (or, where marked, quoted entries) of public test pages, as a web search returned them on
2026-12-23. Page titles are not printed patient reports: a report can shorten or extend them. Names were copied before
they were run, and none was left out for its result. A name that orders more than one result is kept as a negative: it
must not be matched to a single test.
"""
import hashlib
import json
import sys
from pathlib import Path


def digest(names: list) -> str:
    return hashlib.sha256(json.dumps(names, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def main() -> int:
    cmd, path = sys.argv[1], Path(sys.argv[2])
    d = json.loads(path.read_text(encoding="utf-8"))
    if cmd == "freeze":
        d["sha256"] = digest(d["names"])
        d["laboratories"] = len({n["laboratory"] for n in d["names"]})
        path.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(d["sha256"], len(d["names"]), "names", d["laboratories"], "laboratories")
        return 0
    if digest(d["names"]) != d["sha256"]:
        raise SystemExit("the list differs from its frozen hash")
    from preventvital.labs.catalogue import get_catalogue
    from preventvital.labs.docintel.identity import classify
    cat, rows = get_catalogue(), []
    for n in d["names"]:
        m = cat.lookup(n["name"])
        got = classify(n["name"], m)["test_id"]
        rows.append({**n, "got": got, "method": m.method, "ok": got == n["test"]})
    pos, neg = [r for r in rows if r["test"]], [r for r in rows if not r["test"]]
    res = {"list": path.name, "sha256": d["sha256"], "catalogue_version": cat.version, "laboratories": d["laboratories"],
           "names_of_the_13_tests": len(pos), "recognised": sum(r["ok"] for r in pos),
           "different_spellings": len({r["name"] for r in pos}),
           "different_spellings_recognised": len({r["name"] for r in pos if r["ok"]}),
           "matched_to_a_wrong_test": sum(r["got"] not in (None, r["test"]) for r in rows),
           "other_names": len(neg), "other_names_matched": sum(r["got"] is not None for r in neg),
           "not_recognised": [[r["laboratory"], r["name"]] for r in pos if not r["ok"]],
           "wrong": [[r["laboratory"], r["name"], r["got"]] for r in rows if r["got"] not in (None, r["test"])], "rows": rows}
    Path(sys.argv[3]).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
