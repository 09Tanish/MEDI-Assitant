"""
Loads the local medical knowledge base and retrieves relevant entries using
TF-IDF vectorisation and cosine similarity (scikit-learn).

Two vectorisers are combined so retrieval tolerates both paraphrases (word
n-grams over lemmatised text) and typos (character n-grams).
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .nlp_processor import NLPProcessor, get_processor

logger = logging.getLogger(__name__)

DEFAULT_KB_PATH = Path(__file__).resolve().parent.parent / "database" / "medical_knowledge.json"


class KnowledgeBaseError(RuntimeError):
    """Raised when the knowledge base file is missing or malformed."""


@dataclass
class Document:
    doc_id: str
    kind: str          # condition | medication | first_aid | glossary | faq
    title: str
    text: str          # text that is indexed
    ref: dict = field(repr=False, default_factory=dict)  # original record


@dataclass
class Match:
    document: Document
    score: float


def load_knowledge_base(path: str | Path = DEFAULT_KB_PATH) -> dict:
    path = Path(path)
    if not path.exists():
        raise KnowledgeBaseError(f"Knowledge base not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise KnowledgeBaseError(f"Knowledge base is not valid JSON: {exc}") from exc
    for key in ("conditions", "symptom_lexicon", "medications", "first_aid", "glossary", "faqs"):
        if key not in data:
            raise KnowledgeBaseError(f"Knowledge base missing section '{key}'")
    for cond in data["conditions"]:
        for req in ("id", "name", "description", "symptoms", "causes", "risk_factors",
                    "prevention", "management", "when_to_seek_care"):
            if req not in cond:
                raise KnowledgeBaseError(f"Condition {cond.get('id')} missing '{req}'")
    return data


class KnowledgeRetriever:
    """TF-IDF + cosine-similarity search over every KB entry."""

    def __init__(self, kb: dict | None = None, nlp: NLPProcessor | None = None) -> None:
        self.kb = kb if kb is not None else load_knowledge_base()
        self.nlp = nlp or get_processor()
        self.documents = self._build_documents()
        self._alias_index = self._build_alias_index()
        corpus = [self.nlp.clean_text(d.text) for d in self.documents]
        raw = [self.nlp.normalize(d.text) for d in self.documents]
        self._word_vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        self._char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self._word_matrix = self._char_matrix = None
        if self.documents:  # an empty view (nothing released) finds nothing; see preventvital/assurance/content_policy.py
            self._word_matrix = self._word_vec.fit_transform(corpus)
            self._char_matrix = self._char_vec.fit_transform(raw)

    # ------------------------------------------------------------- building
    def _build_documents(self) -> list[Document]:
        docs: list[Document] = []
        lex = self.kb["symptom_lexicon"]
        for c in self.kb["conditions"]:
            sym_words = " ".join(lex.get(s, [s.replace("_", " ")])[0] for s in c["symptoms"])
            text = " ".join([
                c["name"], " ".join(c.get("aliases", [])) * 2, c["description"], sym_words,
                c.get("symptom_notes", ""), " ".join(c["causes"]), " ".join(c["prevention"]),
            ])
            docs.append(Document(c["id"], "condition", c["name"], text, c))
        for m in self.kb["medications"]:
            text = " ".join([m["name"], " ".join(m.get("aliases", [])) * 2, m["drug_class"],
                             " ".join(m["common_uses"]), "medicine medication drug tablet"])
            docs.append(Document(m["id"], "medication", m["name"], text, m))
        for f in self.kb["first_aid"]:
            text = " ".join([f["title"], " ".join(f.get("aliases", [])) * 2, "first aid", " ".join(f["steps"])])
            docs.append(Document(f["id"], "first_aid", f["title"], text, f))
        for i, g in enumerate(self.kb["glossary"]):
            text = " ".join([g["term"], " ".join(g.get("aliases", [])), "meaning definition term", g["definition"]])
            docs.append(Document(f"term_{i}", "glossary", g["term"], text, g))
        for i, q in enumerate(self.kb["faqs"]):
            docs.append(Document(f"faq_{i}", "faq", q["question"], q["question"] + " " + q["question"] + " " + q["answer"], q))
        return docs

    def _build_alias_index(self) -> list[tuple[re.Pattern, Document]]:
        """Exact-name patterns so 'what is asthma' always finds asthma."""
        index = []
        for d in self.documents:
            names = {d.title.lower()}
            names.update(a.lower() for a in d.ref.get("aliases", []))
            if d.kind == "glossary":
                names.add(d.ref["term"].lower())
            for name in names:
                if len(name) < 2:
                    continue
                pattern = re.compile(r"\b" + re.escape(self.nlp.normalize(name)) + r"\b")
                index.append((pattern, d, len(name)))
        # Longer names first so "type 2 diabetes" beats "diabetes", "stomach flu" beats "flu".
        index.sort(key=lambda x: -x[2])
        return [(p, d) for p, d, _ in index]

    # --------------------------------------------------------------- search
    def find_by_name(self, text: str, kinds: tuple[str, ...] | None = None) -> list[Document]:
        norm = self.nlp.normalize(text)
        found: list[Document] = []
        consumed = norm
        for pattern, doc in self._alias_index:
            if kinds and doc.kind not in kinds:
                continue
            if pattern.search(consumed) and doc not in found:
                found.append(doc)
                consumed = pattern.sub(" ", consumed)  # avoid "flu" re-matching inside "stomach flu"
        return found

    def search(self, text: str, top_k: int = 3, kinds: tuple[str, ...] | None = None,
               min_score: float = 0.12) -> list[Match]:
        if not text or not text.strip() or not self.documents:
            return []
        q_word = self._word_vec.transform([self.nlp.clean_text(text)])
        q_char = self._char_vec.transform([self.nlp.normalize(text)])
        word_sim = cosine_similarity(q_word, self._word_matrix)[0]
        char_sim = cosine_similarity(q_char, self._char_matrix)[0]
        scores = 0.65 * word_sim + 0.35 * char_sim
        # Boost entries whose name/alias appears verbatim in the query.
        for doc in self.find_by_name(text, kinds):
            scores[self.documents.index(doc)] += 0.5
        ranked = sorted(range(len(self.documents)), key=lambda i: scores[i], reverse=True)
        out: list[Match] = []
        for i in ranked:
            doc = self.documents[i]
            if kinds and doc.kind not in kinds:
                continue
            if scores[i] < min_score:
                break
            out.append(Match(doc, float(scores[i])))
            if len(out) >= top_k:
                break
        return out

    # ------------------------------------------------------------ accessors
    def condition(self, cond_id: str) -> dict | None:
        return next((c for c in self.kb["conditions"] if c["id"] == cond_id), None)

    def medication_names(self) -> list[str]:
        return [m["name"] for m in self.kb["medications"]]
