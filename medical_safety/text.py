"""
Text preprocessing for the shared safety decision and for MediBot's own search.

Uses NLTK (WordNet lemmatizer) and spaCy when they and their data are
available locally, and falls back to a built-in light normaliser otherwise,
so the app always runs offline even on a fresh machine.
"""
from __future__ import annotations

import logging
import re
import unicodedata
from functools import lru_cache

logger = logging.getLogger(__name__)

# A compact English stop-word list (kept local so no download is needed).
# Negations and medically meaningful words are deliberately NOT included.
STOP_WORDS = frozenset(
    """a an the and or but if then so of to in on at by for with from up down
    out over under again further once here there when where why how all any both
    each few more most other some such own same than too very can will just
    should now i me my myself we our ours you your yours he him his she her hers
    it its they them their what which who whom this that these those am is are
    was were be been being have has had having do does did doing would could
    please tell about know want get got also really like i'm im ive i've hi
    hello hey claude medibot""".split()
)

NEGATIONS = frozenset({"no", "not", "never", "without", "dont", "don't", "doesnt",
                       "doesn't", "didnt", "didn't", "denies", "deny", "none", "nor"})

# Common contractions and informal spellings that affect matching.
_REPLACEMENTS = {
    r"\bcan't\b": "cannot",
    r"\bcant\b": "cannot",
    r"\bwon't\b": "will not",
    r"(\w)n't\b": r"\1 not",
    r"\bdont\b": "do not",
    r"\bdoesnt\b": "does not",
    r"\bdidnt\b": "did not",
    r"\bdiarhea\b": "diarrhea",
    r"\bdiarrhoea\b": "diarrhea",
    r"\bfeaver\b": "fever",
    r"\bfevr\b": "fever",
    r"\bheadach\b": "headache",
    r"\bcaugh\b": "cough",
    r"\bcoff\b": "cough",
    r"\bthroath\b": "throat",
    r"\bvomitting\b": "vomiting",
    r"\bnauseus\b": "nauseous",
    r"\bbreath(e)?ing\b": "breathing",
    r"\btummy\b": "tummy",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


class NLPProcessor:
    """Normalises, tokenises and lemmatises user text."""

    def __init__(self) -> None:
        self._lemmatizer = self._load_nltk_lemmatizer()
        self._spacy = self._load_spacy()
        logger.info("NLP backends: nltk_lemmatizer=%s spacy=%s",
                    bool(self._lemmatizer), bool(self._spacy))

    # ------------------------------------------------------------------ setup
    @staticmethod
    def _load_nltk_lemmatizer():
        try:
            from nltk.stem import WordNetLemmatizer
            lem = WordNetLemmatizer()
            lem.lemmatize("tests")  # raises LookupError if WordNet data is missing
            return lem
        except Exception:  # noqa: BLE001 - any failure means fall back
            return None

    @staticmethod
    def _load_spacy():
        try:
            import spacy
            return spacy.load("en_core_web_sm", disable=["ner", "parser"])
        except Exception:  # noqa: BLE001
            return None

    @property
    def backend(self) -> str:
        if self._spacy:
            return "spacy"
        if self._lemmatizer:
            return "nltk"
        return "builtin"

    # --------------------------------------------------------------- pipeline
    @staticmethod
    def normalize(text: str) -> str:
        """Lower-case, strip accents and odd characters, expand contractions."""
        if not isinstance(text, str):
            return ""
        text = unicodedata.normalize("NFKD", text)
        text = text.encode("ascii", "ignore").decode("ascii")
        text = text.lower().replace("’", "'")
        for pattern, repl in _REPLACEMENTS.items():
            text = re.sub(pattern, repl, text)
        text = re.sub(r"[^a-z0-9'\s\-/.,?!]", " ", text)
        text = text.replace("-", " ").replace("/", " ")
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def tokenize(text: str) -> list[str]:
        return _TOKEN_RE.findall(text)

    @lru_cache(maxsize=4096)  # noqa: B019 - one processor per application, kept for its whole life
    def lemma(self, token: str) -> str:
        if self._lemmatizer:
            return self._lemmatizer.lemmatize(self._lemmatizer.lemmatize(token), "v")
        return self._light_lemma(token)

    @staticmethod
    def _light_lemma(token: str) -> str:
        """A conservative suffix stripper used when no NLP data is installed."""
        if len(token) <= 4:
            return token
        for suffix, repl in (("ies", "y"), ("sses", "ss"), ("ing", ""), ("ed", ""), ("es", "e"), ("s", "")):
            if token.endswith(suffix) and len(token) - len(suffix) >= 3:
                if suffix == "s" and token.endswith(("ss", "us", "is")):
                    return token
                return token[: -len(suffix)] + repl
        return token

    def preprocess(self, text: str, keep_stopwords: bool = False) -> list[str]:
        """Return lemmatised tokens suitable for vectorisation."""
        norm = self.normalize(text)
        if self._spacy:
            tokens = [t.lemma_.lower() for t in self._spacy(norm) if not t.is_punct and not t.is_space]
        else:
            tokens = [self.lemma(t) for t in self.tokenize(norm)]
        if not keep_stopwords:
            tokens = [t for t in tokens if t not in STOP_WORDS]
        return tokens

    def clean_text(self, text: str) -> str:
        """Preprocessed tokens joined back into a string (used by TF-IDF)."""
        return " ".join(self.preprocess(text))

    @staticmethod
    def is_negated(text: str, start: int, window: int = 4) -> bool:
        """True if one of the few words immediately before `start` is a negation.

        Stops at clause boundaries ("but", punctuation) so "no fever but chest
        pain" is not treated as negating chest pain.
        """
        before = text[:start]
        before = re.split(r"[.,;!?]|\bbut\b|\bhowever\b|\band now\b", before)[-1]
        words = before.split()[-window:]
        return any(w.strip("'") in NEGATIONS for w in words)


_default: NLPProcessor | None = None


def get_processor() -> NLPProcessor:
    """Shared singleton so models/data load once."""
    global _default
    if _default is None:
        _default = NLPProcessor()
    return _default
