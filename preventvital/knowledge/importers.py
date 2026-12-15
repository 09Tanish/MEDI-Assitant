"""
Importer for the existing MediBot knowledge base (database/medical_knowledge.json).

Each KB entry becomes one document so citations point at a specific entry. The
entries are MediBot's own plain-language summaries of MedlinePlus, CDC, WHO and
NHS material: they are recorded as such (organization "MediBot knowledge base",
with the summarised sources listed in `extra.cited_sources`), never as if the
cited organisation had published that text. The KB states it is NOT clinically
reviewed, so every entry is imported as `pending_review`.
"""

from __future__ import annotations

import json
from pathlib import Path

from .documents import LoadedDocument, Section, checksum, normalize_text, parse_metadata

ORGANIZATION = "MediBot knowledge base"
LICENSE = "Paraphrased summary; MedlinePlus/CDC sources public domain; WHO/NHS cited for reference"
CATEGORIES = {
    "condition": "conditions",
    "medication": "medicines",
    "first_aid": "first_aid",
    "glossary": "terminology",
    "faq": "faq",
    "tip": "prevention_lifestyle",
}


def _items(values) -> str:
    return "\n".join(f"{v.rstrip('.')}." for v in values if v)


def _doc(
    kind: str, key: str, title: str, sections: list[Section], sources: list[dict], raw: dict, kb_meta: dict
) -> LoadedDocument:
    sources = [s for s in (sources or []) if isinstance(s, dict) and s.get("url")]
    meta = parse_metadata(
        {
            "doc_key": f"medibot-kb/{kind}/{key}",
            "title": f"{title} (MediBot summary)",
            "organization": ORGANIZATION,
            "source_url": sources[0]["url"] if sources else None,
            "license": LICENSE,
            "category": CATEGORIES[kind],
            "extra": {
                "cited_sources": sources,
                "kb_version": kb_meta.get("version"),
                "kb_last_updated": kb_meta.get("last_updated"),
                "kb_entry_kind": kind,
            },
        }
    )
    clean = [Section(normalize_text(s.text), s.heading) for s in sections if s.text and s.text.strip()]
    data = json.dumps(raw, sort_keys=True, ensure_ascii=False).encode()
    return LoadedDocument(meta, "json", checksum(data), clean, "medical_knowledge.json")


def medibot_documents(path: str | Path) -> list[LoadedDocument]:
    kb = json.loads(Path(path).read_text(encoding="utf-8"))
    meta = kb.get("metadata", {})
    lex = kb.get("symptom_lexicon", {})
    docs: list[LoadedDocument] = []
    for c in kb.get("conditions", []):
        symptoms = ", ".join(lex.get(s, [s.replace("_", " ")])[0] for s in c.get("symptoms", []))
        secs = [
            Section(c["description"], "Overview"),
            Section(f"Common symptoms include {symptoms}. {c.get('symptom_notes', '')}", "Symptoms"),
            Section(_items(c.get("causes", [])), "Causes"),
            Section(_items(c.get("risk_factors", [])), "Risk factors"),
            Section(_items(c.get("prevention", [])), "Prevention"),
            Section(_items(c.get("management", [])), "Management"),
            Section(_items(c.get("when_to_seek_care", [])), "When to seek care"),
        ]
        docs.append(_doc("condition", c["id"], c["name"], secs, c.get("sources"), c, meta))
    for m in kb.get("medications", []):
        secs = [
            Section(f"{m['name']} is a {m['drug_class']}.", "Overview"),
            Section(_items(m.get("common_uses", [])), "Common uses"),
            Section(_items(m.get("important_cautions", [])), "Important cautions"),
            Section(_items(m.get("common_side_effects", [])), "Common side effects"),
        ]
        docs.append(_doc("medication", m["id"], m["name"], secs, m.get("sources"), m, meta))
    for f in kb.get("first_aid", []):
        secs = [Section(_items(f.get("steps", [])), "Steps"), Section(_items(f.get("do_not", [])), "Do not")]
        docs.append(_doc("first_aid", f["id"], f["title"], secs, f.get("sources"), f, meta))
    for g in kb.get("glossary", []):
        key = g["term"].lower().replace(" ", "-")
        docs.append(
            _doc(
                "glossary",
                key,
                g["term"],
                [Section(f"{g['term']}: {g['definition']}", "Definition")],
                g.get("sources"),
                g,
                meta,
            )
        )
    for i, q in enumerate(kb.get("faqs", [])):
        docs.append(
            _doc(
                "faq",
                f"faq-{i + 1:02d}",
                q["question"],
                [Section(q["answer"], q["question"])],
                q.get("sources"),
                q,
                meta,
            )
        )
    for i, t in enumerate(kb.get("health_tips", [])):
        docs.append(
            _doc("tip", f"tip-{i + 1:02d}", t["title"], [Section(t["text"], t["title"])], t.get("sources"), t, meta)
        )
    return docs
