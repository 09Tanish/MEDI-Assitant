"""
Phase 18B (I07, I08): controlled query expansion from terminology v2.

`expand(query)` never rewrites the user's words. It returns the original query plus a list of added terms, each with
the entry and relation that produced it, and a list of terms it refused to add:

  * only equivalent wording is added: preferred term, synonyms, patient terms, spelling variants, unambiguous
    abbreviations, regional (romanized / native script) forms -> the English preferred term
  * narrower / broader / related-not-equivalent terms are never added (they are reported as `not_expanded`)
  * ambiguous abbreviations (CA, CR, MS, ICD, PE, CHD, ...) are never resolved to one meaning
  * negated mentions ("no chest pain", "not diabetic", "without fever", "nahi") are not expanded, so expansion cannot
    turn "no chest pain" into a positive chest-pain query
  * non-equivalence pairs (cardiac arrest vs myocardial infarction, ...) are checked again at expansion time

At runtime only entries with review_status "reviewed" and active=true are used (none are, as of Phase 18B), so the
production query path is unchanged. `include_unreviewed=True` exists for the offline evaluation that informs the
reviewers whether expansion helps retrieval (tools/evaluate_phase18b.py, terminology_expansion); it is never enabled by config.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

V2_PATH = Path(__file__).resolve().parents[2] / "knowledge" / "terminology" / "terminology_v2.json"
_NEG = re.compile(r"\b(no|not|without|denies|never|nahi|nahin|ledu|kaadu)\b(?:\s+\w+){0,3}\s*$", re.I)


def _norm(t: str) -> str:
    return " ".join(re.sub(r"[-_/]", " ", t.lower()).split())


@lru_cache(maxsize=4)
def load(path: str = str(V2_PATH)) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _usable(entry: dict, include_unreviewed: bool) -> bool:
    return include_unreviewed or (entry.get("review_status") == "reviewed" and entry.get("active") is True)


def _surface_forms(t: dict, include_unreviewed: bool) -> list[tuple[str, str]]:
    forms = [(t["preferred_term"].split(" (")[0], "preferred_term")]
    forms += [(x, "synonym") for x in t["synonyms"]]
    forms += [(x, "patient_term") for x in t["patient_terms"]]
    forms += [(x, "spelling_variant") for x in t["spelling_variants"]]
    forms += [(a["text"], "abbreviation") for a in t["abbreviations"] if not a["ambiguous"]]
    for r in t.get("regional", []):
        if include_unreviewed or (r.get("review_status") == "reviewed" and r.get("active") is True):
            if not (t["emergency_term"] and not r.get("safety_ref")) or include_unreviewed:
                forms.append((r["text"], f"regional:{r['language']}:{r['script']}"))
    return forms


@lru_cache(maxsize=8)
def _index(include_unreviewed: bool, path: str = str(V2_PATH)) -> tuple[list, dict, set]:
    data = load(path)
    pats = []
    for t in data["terms"]:
        if not _usable(t, include_unreviewed):
            continue
        for form, kind in _surface_forms(t, include_unreviewed):
            f = _norm(form)
            if len(f) < 2:
                continue
            pats.append((re.compile(r"(?<![\w])" + re.escape(f) + r"(?![\w])", re.I), t["id"], form, kind))
    pats.sort(key=lambda p: -len(p[2]))  # longest match first ("type 2 diabetes" before "diabetes")
    ambiguous = {a["text"].lower(): a["meanings"] for a in data["ambiguous_abbreviations"]}
    noneq = {(_norm(x["a"]), _norm(x["b"])) for x in data["non_equivalences"]}
    noneq |= {(b, a) for a, b in noneq}
    return pats, ambiguous, noneq


def expand(query: str, *, include_unreviewed: bool = False, path: str = str(V2_PATH)) -> dict:
    data = load(path)
    by_id = {t["id"]: t for t in data["terms"]}
    pats, ambiguous, noneq = _index(include_unreviewed, path)
    q = _norm(query)
    matched, added, negated, not_expanded = [], [], [], []
    taken: list[tuple[int, int]] = []
    for rx, tid, _form, kind in pats:
        for m in rx.finditer(q):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            if _NEG.search(q[:m.start()]):
                negated.append({"term_id": tid, "text": m.group(0)})
                continue
            matched.append({"term_id": tid, "text": m.group(0), "via": kind})
    seen = set(q.split())
    for mt in matched:
        t = by_id[mt["term_id"]]
        candidates = [t["preferred_term"].split(" (")[0]] + t["synonyms"]
        if mt["via"].startswith("regional") or mt["via"] in ("abbreviation", "patient_term"):
            candidates += [a["text"] for a in t["abbreviations"] if not a["ambiguous"]][:1]
        for c in candidates:
            nc = _norm(c)
            if nc in q or any((_norm(mt["text"]), nc) == pair for pair in noneq):
                continue
            if all(w in seen for w in nc.split()):
                continue
            added.append({"term": c, "term_id": t["id"], "relation": "equivalent", "from": mt["text"]})
            seen.update(nc.split())
        for rel in ("narrower", "broader", "related_not_equivalent"):
            for x in t[rel]:
                not_expanded.append({"term": x, "term_id": t["id"], "relation": rel})
    amb = [{"text": w, "meanings": ambiguous[w]} for w in re.findall(r"[a-z]+", query.lower()) if w in ambiguous
           and re.search(rf"\b{w.upper()}\b", query)]
    expanded = query if not added else query + " " + " ".join(a["term"] for a in added)
    return {"original": query, "expanded": expanded, "added": added, "matched": matched, "negated": negated,
            "not_expanded": not_expanded, "ambiguous_abbreviations": amb,
            "terminology_version": data["version"], "unreviewed_used": include_unreviewed}
