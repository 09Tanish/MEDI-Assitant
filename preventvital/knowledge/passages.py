"""
Which passage answers a basic question (audit package 5: AUD-02-001 wrong conditions, AUD-05-002 readability).

Retrieval compares words and meaning, so "heat stroke" found stroke, "diabetes insipidus" found diabetes, and "non-Hodgkin"
found Hodgkin lymphoma. For a question of the form "what is / causes / symptoms / treatment ... of X" this module
  1. reads X as a whole name, together with the names that mean the same (`SAME`) and its abbreviation;
  2. takes only documents or sections named X, never one named after another condition that shares a word with it;
  3. picks the section whose heading says what is asked, plain wording first;
  4. quotes from its start, sentences as sentences and lists as lists.
Nothing is generated. Left out are only pronunciation notes and pop-up definitions that a page inserts into a sentence.

`SAME` holds common names of one condition. A clinician must review it [CLINICAL].
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .spelling import canonical
from .terminology import ABBREVIATIONS

SAME: tuple[tuple[str, ...], ...] = (
    ("high blood pressure", "hypertension"), ("heart attack", "myocardial infarction"),
    ("low blood glucose", "low blood sugar", "hypoglycemia"), ("high blood glucose", "high blood sugar", "hyperglycemia"),
    ("obesity", "overweight obesity", "overweight"), ("cholesterol", "high cholesterol", "blood cholesterol"),
    ("kidney cancer", "renal cell cancer"), ("colorectal cancer", "colon cancer", "bowel cancer"),
    ("coronary heart disease", "coronary artery disease"), ("anemia", "low hemoglobin"),
    ("hypothyroidism", "underactive thyroid"), ("hyperthyroidism", "overactive thyroid"),
    ("fatty liver disease", "nafld nash", "nonalcoholic fatty liver disease"), ("tuberculosis", "tb"),
    ("stomach cancer", "gastric cancer"), ("oral cancer", "mouth cancer"), ("uterine cancer", "endometrial cancer"),
    ("peripheral arterial disease", "peripheral artery disease"), ("chronic obstructive pulmonary disease", "copd"),
    ("atrial fibrillation", "afib"), ("deep vein thrombosis", "dvt"), ("pulmonary embolism", "pe"),
    ("congenital heart disease", "congenital heart defect"), ("cardiac arrest", "sudden cardiac arrest"),
    ("flu", "influenza"), ("acid reflux", "gerd", "gastroesophageal reflux disease"), ("migraine", "migraine headache"),
    ("urinary tract infection", "uti"), ("enlarged prostate", "benign prostatic hyperplasia"),
    ("arrhythmia", "irregular heartbeat"), ("gallstone", "gall stone"), ("heat stroke", "heatstroke"),
    ("creatinine", "serum creatinine"), ("microalbumin creatinine ratio", "urine albumin creatinine ratio"),
)
_NOT_A_NAME = {frozenset(("chest", "pain"))}      # "Angina (Chest Pain)": chest pain has many other causes

# What is asked: pattern in the question, pattern in a heading or document title, wording of a sentence that says it.
FACETS: dict[str, tuple[re.Pattern, re.Pattern, re.Pattern]] = {k: tuple(re.compile(p, re.I) for p in v) for k, v in {  # type: ignore[misc]
    "outlook": (r"\b(survival|life expectancy|prognosis|outlook)\b", r"\b(survival|life expectancy|prognosis|outlook)\b",
                r"\b(survival|surviv\w+|life expectancy|prognosis|outlook)\b"),
    "symptoms": (r"\b(symptoms?|signs?)\b", r"\b(symptoms?|signs)\b",
                 r"\b(symptoms?|signs?|feel\w*|may have|may notice)\b"),
    "causes": (r"\bcause[sd]?\b|^why (do|does|is|are)\b(?!.*\b(important|need|call)\b)", r"\b(causes?|caused|why (do|does) .*(happen|develop|occur|get))\b",
               r"\b(causes?|caused|due to|because|leads? to|results? (from|in)|triggers?|happens? when|develops? when|occurs? when)\b"),
    "treatment": (r"\b(treat\w*|therap\w+|managed?)\b", r"\b(treat\w*|therap\w+|manag\w+)\b",
                  r"\b(treat\w*|therap\w+|medicines?|surger\w+|manag\w+|procedures?|lifestyle)\b"),
    "prevention": (r"\b(prevent\w*|avoid|(lower|reduce) (the |my |your )?risk)\b", r"\b(prevent\w*|(lower|reduc\w+) .*risk|(keep|protect) .*(healthy|safe))\b",
                   r"\b(prevent\w*|avoid\w*|lower\w*|reduc\w*|protect\w*|quit\w*|healthy)\b"),
    "action": (r"\b(first aid|things? to do|what (should|can|do) (i|you|we) do|what to do)\b", r"\b(first aid|what (should|can|do) (i|you) do|emergency|treat\w*)\b",
               r"\b(call|get|go to|help|treat\w*|hospital)\b"),
    "complications": (r"\bcomplications?\b", r"\b(complications?|other health problems|problems can .* cause)\b",
                      r"\b(complications?|leads? to|can (cause|damage|increase|raise|result)|may cause)\b"),
    "tests": (r"\b(diagnos\w+|tested|detect\w*|screening)\b", r"\b(diagnos\w+|tests?|tested|screening)\b", r"\b(diagnos\w+|tests?|exam\w*|scan|check)\b"),
    "types": (r"\b(types|what type|kinds?|categories|components|forms|stages)\b", r"\b(types|kinds|forms|stages)\b",
              r"\b(types|kinds|categories|forms|stages)\b"),
    "diet": (r"\b(diet|eat|foods?)\b", r"\b(diet|eat\w*|nutrition|foods?)\b", r"\b(diet|eat\w*|foods?|meals?|drinks?)\b"),
    "importance": (r"\bimportant\b|\bwhy do (i|we|you) need\b", r"\b(why .*(important|need)|what does .* do|^what (is|are))\b",
                   r"\b(needs?|helps?|important|role)\b"),
    "risk": (r"\b(risk factors?|at risk|more likely)\b", r"^(?!.*\b(reduc|lower)).*\b(risk|more likely)\b",
             r"\b((?<!at )risk|at risk (for|of)|more likely)\b"),
}.items()}
_PURPOSE = re.compile(r"^what (?:does|do) (?:an? |the )?(?P<x>.+?) (?:show|measure|check|tell|test for)\b", re.I)
_DEFINITION = re.compile(r"^\s*(?:what|what's|whats)\s+(?:is|are)\b", re.I)
_MAIN = re.compile(r"\b(main|most common|leading|number one|primary|top)\b|#\s?1\b", re.I)
_MAIN_CAUSE = re.compile(r"\b(main|most common|leading|usual|primary|major)\b[^.]{0,30}\bcauses?\b", re.I)
_IS_CAUSED = re.compile(r"\b(caused by|causes? of|can cause|that cause|causes?|happens when|develops when|is due to|results? from)\b", re.I)

_FACET_WORDS = set("""symptom symptoms sign signs cause causes caused causing treatment treatments treat treated treating therapy
 prevent prevention preventing prevented diagnosis diagnosing diagnosed test tests testing tested screening definition facts fact basics
 overview about risk risks factor factors type types kind kinds category categories component components form forms survival
 expectancy prognosis outlook management managing managed living data statistics complications recovery blood_test your body
 diet eat eating foods food nutrition healthy important screenings option options available exist exists lower lowering reduce reducing warning early detection sheet checkup information general""".split())
_NOISE = set("""what whats is are was the a an of for to in on with and or do does did can could will would should how why who when which it its
 be by from as at that this these those you your i my me we they their there if some any main most common first last early late
 leading top primary usual typical actual actually really having have has get gets got getting give show measure number one two
 three four five six seven eight nine ten possible known different other people person someone everyone happen happens mean
 means called keep protect stay know need things thing also between during after before abnormal real true exactly usually often very much many
 life long short term years year""".split()) - {"blood"}
_POPULATION = {"woman": "women", "women": "women", "female": "women", "females": "women", "man": "men", "men": "men", "male": "men",
               "males": "men", "child": "children", "children": "children", "childhood": "children", "kids": "children",
               "infants": "children", "babies": "children", "toddlers": "children", "teens": "teens", "teenagers": "teens",
               "adults": "adults", "adult": "adults", "elderly": "older adults", "seniors": "older adults",
               "pregnancy": "pregnancy", "pregnant": "pregnancy"}
_KEEP_NUMBER_AFTER = {"type", "vitamin", "stage", "grade", "factor", "omega", "hepatitis", "essential"}
_WORD = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")
_SINGULAR_KEEP = ("ss", "us", "is")


def _singular(w: str) -> str:
    if w.endswith("'s"):
        w = w[:-2]
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith(_SINGULAR_KEEP) else w


def words(text: str) -> list[str]:
    """Words of a name in order: spelling folded, plural removed, "non X" joined."""
    out: list[str] = []
    for w in _WORD.findall(re.sub(r"\bnon[ -](?=[a-z])", "non-", canonical(text.replace("’", "'").replace("\\'", "'")))):
        out.append(_singular(w))
    return out


def name_words(text: str) -> tuple[list[str], str | None, bool]:
    """(words that name the subject, population named, names a test) of a question, heading or title."""
    raw, out, population, is_test = words(re.sub(r"survival rates?", "survival", text, flags=re.I)), [], None, False
    for i, w in enumerate(raw):
        if w == "test":
            is_test = True
        if w in _POPULATION:
            population = _POPULATION[w]
        elif re.fullmatch(r"\d+(st|nd|rd|th)?", w):
            if i and raw[i - 1] in _KEEP_NUMBER_AFTER:
                out.append(w)
        elif w not in _NOISE and w not in _FACET_WORDS and w + "s" not in _FACET_WORDS and w + "s" not in _NOISE:
            out.append(w)
    return out, population, is_test


def _outside(text: str) -> str:
    """Without the short name in brackets: "tuberculosis (TB)"."""
    return re.sub(r"\([^)]*\)", " ", text)


_SAME = [[frozenset(words(n)) for n in group] for group in SAME]


def variants(name: list[str]) -> set[frozenset[str]]:
    """The name and every name that means the same condition."""
    base = {frozenset(name)}
    for i, w in enumerate(name):
        for meaning in ABBREVIATIONS.get(w.replace("-", ""), ()):
            base.add(frozenset(name[:i] + words(meaning) + name[i + 1:]))
    for group in _SAME:
        if any(b in group for b in base):
            base |= set(group)
    return {b for b in base if b}


def _test_names(name: list[str]) -> set[frozenset[str]]:
    """"ALT Blood Test" is also found as "ALT"."""
    names = variants(name) if name else set()
    return names | {n - {"blood"} for n in names if len(n) > 1}


_TITLE_TAIL = re.compile(r"\s+(?:-|–|—)\s*(?:NCI|Patient Version.*|National .*|CDC|NIH)\s*$|—Patient Version.*$|"
                         r"\((?:summary of WHO[^)]*|MediBot summary|PDQ[^)]*)\)", re.I)


@dataclass
class Name:
    names: set[frozenset[str]]
    population: str | None
    is_test: bool
    facet_text: str         # what the title says it is about ("Stroke: Symptoms" -> "Symptoms")


def title_name(title: str, test_page: bool = False) -> Name:
    text = title
    for _ in range(2):
        text = _TITLE_TAIL.sub("", text)
    head, _sep, tail = text.partition(":")
    inside = re.findall(r"\(([^)]{2,60})\)", head)
    outside = re.sub(r"\([^)]*\)", " ", head)
    name, population, is_test = name_words(outside)
    is_test = is_test or test_page
    names = _test_names(name) if is_test else variants(name) if name else set()
    for alt in inside:
        w, _p, _t = name_words(alt)
        if w and frozenset(w) not in _NOT_A_NAME and not (is_test and len(alt) > 8):
            names |= variants(w)
    _w, tail_population, _t = name_words(tail)
    return Name(names, population or tail_population, is_test, f"{outside} {tail}")


# Names that hold the name of another condition. A question about one of these is never answered from text that does not
# name it, whatever the form of the question [CLINICAL: the list needs a clinician's review].
LOOKALIKE = tuple(frozenset(words(x)) for x in (
    "heat stroke", "heatstroke", "diabetes insipidus", "non-Hodgkin lymphoma", "pulmonary hypertension", "portal hypertension",
    "ocular hypertension", "intracranial hypertension", "white coat hypertension", "fibromyalgia", "cystic fibrosis",
    "pulmonary fibrosis", "pulmonary edema", "sickle cell anemia",
    "aplastic anemia", "pernicious anemia", "kidney infection", "kidney cancer", "kidney stone", "liver cancer", "heart block",
    "viral hepatitis", "psoriatic arthritis", "rheumatoid arthritis", "septic arthritis", "septic shock", "anaphylactic shock"))


def subjects(question: str, library: Library) -> list[Asked]:
    """The conditions and tests of the library that the question names; the longest name where one holds another."""
    w = words(question)
    spans = [(i, i + k) for k in range(5, 0, -1) for i in range(len(w) - k + 1)
             if frozenset(w[i:i + k]) in library.known and (k > 1 or w[i] not in _FACET_WORDS | _NOISE)]
    kept: list[tuple[int, int]] = []
    for a, b in spans:
        if not any(x <= a and b <= y for x, y in kept):
            kept.append((a, b))
    if any(b - a > 1 for a, b in kept):
        kept = [(a, b) for a, b in kept if b - a > 1 or len(w[a]) > 6]
    return [Asked(variants(w[a:b]), " ".join(w[a:b]), [], None, False) for a, b in kept]


def opens_with(sentence: str, asked: Asked) -> bool:
    """"Gum disease, also called ..., is the most common mouth problem ...": the subject starts the sentence."""
    w = words(_outside(sentence))
    w = w[1:] if w[:1] in (["the"], ["a"], ["an"]) else w
    return any(frozenset(w[:len(n)]) == n for n in asked.names)


def about(sentence: str, title: str, asked: Asked) -> bool:
    """The sentence names the subject, or stands on a page that is named after it."""
    return mentions(sentence, asked) or bool(title_name(title).names & asked.names)


def lookalikes(question: str) -> list[Asked]:
    w = words(question)
    found = {n for n in LOOKALIKE for i in range(len(w) - len(n) + 1) if frozenset(w[i:i + len(n)]) == n}
    return [Asked(variants(sorted(n)), " ".join(sorted(n)), [], None, False) for n in sorted(found, key=sorted)]


@dataclass
class Asked:
    names: set[frozenset[str]]
    label: str
    facets: list[str]
    population: str | None
    main: bool
    is_test: bool = False


_RELATION = re.compile(r"^(?:do|does|did|can|could|will|would|is|are)\b", re.I)
_RANGE = re.compile(r"\bnormal\b|\branges?\b|\b(healthy|good|high|low) .{0,30}\blevels?\b", re.I)   # answered, or refused, elsewhere
_OTHER_SUBJECT = re.compile(r"\b(difference|versus|vs|compared?|related|linked|affect\w*|harm\w*|help\w*|without|if)\b", re.I)


# More than one thing in the question: "in the legs", "after a heart attack", "stable and unstable", "raise the chance of".
_MORE = re.compile(r",|\b(or|such as|after|before|during|with|between|among|while|when|like|raise|happens? to|work)\b|"
                   r"\band (?!(its|their|the|what) )|\bin (?!(an? |the )?(women|woman|men|man|females?|males?|child\w*|kids|babies|"
                   r"infants|toddlers|teen\w*|adults?|elderly|older|seniors|pregnan\w*)\b)", re.I)
_WHY = re.compile(r"^why (do|does|is|are) ", re.I)
_WHY_HAPPENS = re.compile(r"\b(happen|occur|develop)\s*\??$|^why do (people|we|i|you|women|men|children) get\b|\bimportant\b|\bneed\b", re.I)
_FORM = re.compile(r"^(what|whats|what's|which|how|why|list|name|tell|explain|causes?|symptoms?|signs?|treatment)\b", re.I)
_USED_FOR = re.compile(r"^what (?:is|are) (?:an? |the )?(?P<x>.+?\b(?:tests?|ratio|panel|profile|count|scan)) (?:used )?for\b|"
                       r"^what (?:is|are) (?:(?:the )?purpose of|measured by) (?:an? |the )?(?P<y>.+?)\s*\??$", re.I)
# About a number, a harm or somebody's opinion, not about the condition itself: the general search answers these.
_OTHER_ASK = re.compile(r"\b(according to|how (many|much|common|often|long)|(risks?|dangers?|harms?|effects?) of|used for)\b|"
                        r"^how (do|does) .+ causes?\b|^what (is|are) .+ screening\s*\??$", re.I)


def understand(question: str) -> Asked | None:
    """The condition or test asked about and what is asked, or None when the question has another form."""
    q = question.strip()
    if _MORE.search(q) or not _FORM.search(q) or (_WHY.search(q) and not _WHY_HAPPENS.search(q)):
        return None
    if _RELATION.search(q) or _OTHER_SUBJECT.search(q) or _RANGE.search(q):
        return None
    m = _PURPOSE.search(q) or _USED_FOR.search(q)
    if m:
        name, population, _t = name_words(next(x for x in m.groups() if x))
        return Asked(_test_names(name), " ".join(name), ["purpose"], population, False, True) if name else None
    if _OTHER_ASK.search(q):
        return None
    facets = [k for k, (ask, _h, _s) in FACETS.items() if ask.search(q)]
    if _DEFINITION.search(q) and (not facets or re.search(r"\band (its|their|the)\b", q, re.I)):
        facets = ["definition", *facets]
    if not facets:
        return None
    if "causes" in facets and re.search(r"\b(that|which|can|could|may) causes?\b|\bcauses? .{3,40} to\b", q, re.I):
        return None
    name, population, is_test = name_words(_outside(q))
    if not name or len(name) > 5:
        return None
    names = _test_names(name) if is_test else variants(name)
    return Asked(names, " ".join(name), facets, population, bool(_MAIN.search(q)), is_test)


# ------------------------------------------------------------------ reading units
_NOTE = r"\s*\([A-Za-z]+(?:[- ][A-Za-z]+)*\):"            # "artery (AR-tuh-ree):" opens a pop-up definition
_GLOSS = re.compile(r"\s*\((?=[^)]*[A-Z]{2})[A-Za-z]+(?:[- ][A-Za-z]+)+\):?")
_GLOSS_TEXT = re.compile(_NOTE + r"\s.{10,700}?[.](?:\s*\*!\*!)?(?:(?=[.,;])|\s+(?=[a-z,;)—–]))", re.S)
_OPEN_NOTE = re.compile(_NOTE)
_JUNK_LINE = re.compile(r"^(español|on this page:?|\*!\*!|learn more.*|see also.*|related.*topics?.*|image.*|source:.*|"
                        r"footnotes?.*|references?|nih: .*|\|.*|key points?)$", re.I)
_LIST_LEAD = re.compile(r"(:|\b(?:include|includes|including|such as|if you|may|are|have|by|to|can|develop\w*|cause|signs|symptoms)\d*)$", re.I)
_AFTER_LIST = re.compile(r"(if|talk|call|tell|these|this|to|ask|see|when|other|others|however|people)\b", re.I)
_LEANS_BACK = re.compile(r"(they|this|these|it|however|also|another|others?|but|instead|such)\b", re.I)
_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(“])")
_FURNITURE = re.compile(r"\b(learn (more )?about|click|this (page|section|summary|fact sheet)|for more information|see (the|our)|"
                        r"visit|questions about|additional information|home page|transcript|video|clinical trials?|read more|figure|table \d|et al|enlarge)\b|\[ ?\]|\[ , ?\]", re.I)
_SEVERAL = re.compile(r"\b(two|three|four|five|six|several|options|steps|types)\b", re.I)
MAX_ITEMS = 10
MAX_WORDS = 95


@dataclass
class Unit:
    text: str
    items: list[str] = field(default_factory=list)
    more: bool = False          # the source lists more items than are shown

    def shown(self) -> str:
        return "\n• ".join([self.text, *self.items])


def without_glosses(text: str) -> str:
    """"arteries (ARR-tuh-ree): A blood vessel ... lungs. at high pressure" -> "arteries at high pressure"."""
    text = _GLOSS_TEXT.sub(" ", text)
    return re.sub(r"\s+([,.;:)])", r"\1", re.sub(r"[ \t]+", " ", text)).replace("..", ".")


def reading_units(text: str) -> list[Unit]:
    """A passage as sentences and lists. A sentence that still holds a pop-up definition is left out."""
    lines = [x.strip() for x in without_glosses(text).split("\n")]
    lines = [x for x in lines if x and not _JUNK_LINE.match(x)]
    out: list[Unit] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        sents = _SPLIT.split(line)
        for s in sents[:-1]:
            out.append(Unit(s.strip()))
        last, i = sents[-1].strip(), i + 1
        if _LIST_LEAD.search(last) and i < len(lines):
            items: list[str] = []
            nested = lines[i].endswith(":") and i + 1 < len(lines)
            full = lines[i + nested][-1:] in ".!?"    # items written as sentences, or as fragments
            while i < len(lines) and len(lines[i]) < (600 if full else 260) and (not items or not lines[i].endswith(":")):
                if not full and lines[i][-1:] in ".!?" and items:
                    break                             # back to running text
                if items and full and _AFTER_LIST.match(lines[i]):
                    break
                items.append(_SPLIT.split(lines[i])[0] if full else lines[i])     # a long item: its first sentence
                i += 1
            if items:
                out.append(Unit(last if last.endswith(":") else last + ":", items[:MAX_ITEMS], len(items) > MAX_ITEMS))
                continue
        out.append(Unit(last))
    good = []
    for u in out:
        if u.text.endswith("?"):
            continue                                  # a question of the page's own table of contents
        if any(_OPEN_NOTE.search(x) for x in (u.text, *u.items)):
            continue
        if any(_GLOSS.search(x) for x in (u.text, *u.items)):
            u.text, u.items = _GLOSS.sub("", u.text), [_GLOSS.sub("", x) for x in u.items]
        if not u.items and (u.text[-1:] not in ".!?\"”)" or len(u.text.split()) < 4):
            continue                                  # a heading or a cut-off line, not a sentence
        good.append(u)
    return good


def _syllables(w: str) -> int:
    return max(1, len(re.findall(r"[aeiouy]+", re.sub(r"e$", "", w.lower()))))


def difficulty(units: list[str]) -> float:
    """Flesch-Kincaid grade: used only to prefer the plainer of two passages that both fit."""
    w = re.findall(r"[A-Za-z]+", " ".join(units))
    return 0.39 * len(w) / max(1, len(units)) + 11.8 * sum(map(_syllables, w)) / max(1, len(w)) - 15.59 if w else 99.0


# ------------------------------------------------------------------ choosing
@dataclass
class Picked:
    record: Any
    units: list[Unit]
    facet: str


class Library:
    """The documents of one collection by name; built once per retriever."""

    def __init__(self, records) -> None:
        self.by_doc: dict[str, list] = {}
        for r in records:
            self.by_doc.setdefault(r.doc_key, []).append(r)
        self.names = {k: title_name(v[0].title, "/test/" in k) for k, v in self.by_doc.items()}
        self.known = {n for x in self.names.values() for n in x.names} | {n for g in _SAME for n in g}
        self.sections: dict[frozenset, list] = {}
        for rs in self.by_doc.values():
            for r in rs:
                if r.section and r.evidence_type != "research":
                    h, _p, _t = name_words(_outside(r.section))
                    if h and len(h) <= 5:
                        self.sections.setdefault(frozenset(h), []).append(r)

    def starts_section(self, record) -> bool:
        """A long section is stored in several pieces; the first one holds the start of the answer."""
        same = [r for r in self.by_doc[record.doc_key] if r.section == record.section]
        return same[0].chunk_id == record.chunk_id


def _states(section: str | None) -> bool:
    """Some pages use whole sentences as headings: "Signs of X include blood in the urine and a lump in the abdomen." """
    return section is not None and section.endswith(".") and len(section.split()) > 5


def _heading_fits(record, asked: Asked, doc_named: bool) -> bool:
    """A section inside the right document may still be about something else ("... in people with diabetes")."""
    h, population, _t = name_words(_outside(record.section or ""))
    if population and population != asked.population:
        return False
    if _states(record.section):
        return doc_named
    return not h or frozenset(h) in asked.names or (doc_named and any(set(h) <= n for n in asked.names))


def mentions(text: str, asked: Asked, known=frozenset()) -> bool:
    """The text holds the whole name, its words side by side and not as part of another known name ("heat stroke")."""
    w = words(text)
    for n in asked.names:
        k = len(n)
        for i in range(len(w) - k + 1):
            if frozenset(w[i:i + k]) != n:
                continue
            longer = (frozenset(w[max(0, i - 1):i + k]), frozenset(w[i:i + k + 1]))
            if not any(x != n and x in known and x not in asked.names for x in longer):
                return True
    return False


_BARE = re.compile(r"(an?|when) (?!(person|doctor|healthcare|provider|health))\w+", re.I)
_IS = re.compile(r"\b(?:(?:is|are)(?!\s+(?:not|different|sometimes|often|more|less|also|important|common|usually|treated|diagnosed|"
                 r"caused|used|made|found|preventable|treatable|curable|rare|measured|considered|linked|associated|based|given|done|(?:an?|the|one of the) (?:\w+ )?"
                 r"(?:main|major|leading|common|serious|most|important)\b(?! (?:common )?(?:type|form|kind)))\b)|means|measures|refers to|(?:happens|occurs|develops) when|can occur when)\b", re.I)


# "For most people, X is preventable", "Complications of X are rare": not what X is.
_NOT_ITSELF = re.compile(r"^for \w+ |\b(complications?|symptoms?|signs?|causes?|treatments?|risks?)\b", re.I)


def defines(sentence: str, asked: Asked) -> bool:
    """The sentence opens with the name and says what it is: "Asthma, also called ..., is a ..."."""
    m = _IS.search(sentence)
    if not m or _NOT_ITSELF.search(sentence[: m.start()]):
        return False
    for part in re.sub(r"\([^)]*\)", " ", sentence[: m.start()]).split(","):
        w = name_words(part)[0]
        if w and frozenset(w) in asked.names:
            return True
    return False


_CALLED = re.compile(r"\b(?:is|are) (?:also |sometimes |often |commonly )*(?:called|known as) (?:an? |the )?(?P<x>[^.,;:()]{3,60})", re.I)
_SHORT_NAME = re.compile(r"^[^.,;:()]{3,80}\((?P<x>[^()]{2,40})\)")


def gives_name(sentence: str, asked: Asked) -> bool:
    """The name comes last or in brackets: "Nerve damage from diabetes is called diabetic neuropathy", "Polycystic ovary syndrome (PCOS) is ..."."""
    called = any(frozenset(words(m["x"])) in asked.names for m in _CALLED.finditer(sentence))
    short = _SHORT_NAME.match(sentence)
    return called or bool(short and frozenset(words(short["x"])) in asked.names and _IS.search(sentence, short.end()))


def leans_back(sentence: str) -> bool:
    return bool(_LEANS_BACK.match(sentence))


def _part_of_name(sentence: str, asked: Asked) -> bool:
    """ "Fat is a type of nutrient" opens the page "Dietary Fats"."""
    m = _IS.search(sentence)
    w = frozenset(name_words(sentence[: m.start()])[0]) if m else frozenset()
    return bool(w) and any(w <= n for n in asked.names)


def usable(title: str, text: str, asked: Asked, library: Library) -> bool:
    """For the general search: a passage counts only if it names the condition asked about, not one with a similar name."""
    return bool(title_name(title).names & asked.names) or mentions(text, asked, library.known)


def answers(sentence: str, title: str, asked: Asked) -> bool:
    return any(_says(f, sentence) for f in asked.facets) and (mentions(sentence, asked) or bool(title_name(title).names & asked.names))


def on_the_point(units: list[str], facet: str) -> list[str]:
    """The sentences of a passage that say what was asked; one that leans on the sentence before it stays with it."""
    out: list[str] = []
    before = False
    for i, u in enumerate(units):
        before = i == 0 or _says(facet, u) or (before and bool(_LEANS_BACK.match(u)))
        out += [u] if before else []
    return out


_LISTED = {"complications", "symptoms", "causes", "treatment", "prevention", "types", "risk", "action"}


def pick(library: Library, asked: Asked, eligible, allowed) -> list[Picked]:
    """One passage for each thing asked. `eligible(record)` and `allowed(text)` are the caller's checks."""
    docs = {k for k, n in library.names.items() if n.names & asked.names}
    pool = [(r, True) for k in sorted(docs) for r in library.by_doc[k]]
    pool += [(r, False) for n in sorted(asked.names, key=sorted) for r in library.sections.get(n, []) if r.doc_key not in docs]
    pool = [(r, named) for r, named in pool if r.evidence_type != "research" and not r.doc_key.startswith("pmc/")
            and eligible(r) and _heading_fits(r, asked, named)]
    out: list[Picked] = []
    for facet in asked.facets[:2] + (["definition"] if asked.facets in (["types"], ["purpose"]) else []):
        found = [x for r, named in pool if (x := _candidate(r, named, facet, asked, allowed, library))]
        if found:
            best = max(found, key=lambda x: x[0])[1]
            if facet == "definition" and "definition" not in asked.facets and out:
                break                       # what X is, only when its types are not listed anywhere
            if all(p.record.chunk_id != best.record.chunk_id for p in out):
                out.append(best)
    return out


def _candidate(r, named: bool, facet: str, asked: Asked, allowed, library: Library) -> tuple[tuple, Picked] | None:
    name = library.names[r.doc_key]
    fit = _fit(r, name, facet, named, library)
    units = reading_units(r.text)
    if _states(r.section):
        units.insert(0, Unit(r.section))
    units = _lead(units, facet, asked, allowed, fit, library.known, named,
                  bool(re.match(r"what (is|are)\b", r.section or "", re.I))) if fit else []
    stated = facet != "definition" or any(defines(u.text, asked) for u in units)
    if not units:
        return None
    shown = [x for u in units for x in (u.text, *u.items)]
    listed = any(len(u.items) > 2 and _says(facet, u.text) for u in units) and facet in _LISTED
    cause = _names_cause(shown, asked, library.known) if facet == "causes" else 0
    key = (cause == 2, bool(asked.population) and name.population == asked.population, name.is_test == asked.is_test,
           stated, fit, cause,
           name.population in (None, asked.population), not _asks_other(name.facet_text, facet, name.is_test)
           or facet != "definition" and bool(FACETS[facet][1].search(name.facet_text)) if facet != "purpose" else True,
           listed, library.starts_section(r), any(_says(facet, x) for x in shown),
           sum(len(x.split()) for x in shown) >= 20, named, -difficulty(shown), r.chunk_id)
    return key, Picked(r, units, facet)


def _names_cause(shown: list[str], asked: Asked, known) -> int:
    """2 = says what the main cause is (when that was asked), 1 = "X is caused by ...", 0 = only speaks around it."""
    named = [x for x in shown if mentions(x, asked, known)]
    if asked.main and any(_MAIN_CAUSE.search(x) for x in named):
        return 2
    return int(any(_IS_CAUSED.search(x) for x in named))


def _says(facet: str, text: str) -> bool:
    if facet == "definition":
        return bool(re.search(r"\b(is|are|means|happens when|occurs when|refers to)\b", text))
    if facet == "purpose":
        return bool(re.search(r"\b(measures?|checks?|looks? for|used to|shows?|tests?)\b", text, re.I))
    return bool(FACETS[facet][2].search(text))


def _asks_other(text: str, facet: str, is_test: bool = False) -> bool:
    skip = {facet, "importance", *(("tests",) if is_test else ())}      # "What is a TSH test?" is the page's own subject
    return any(h.search(text) for k, (_a, h, _s) in FACETS.items() if k not in skip)


def _fit(r, name: Name, facet: str, named: bool, library: Library) -> int:
    """3 = the heading asks this very question, 2 = the document is about it, 1 = a sentence may say it, 0 = unusable."""
    section = r.section or ""
    first = library.by_doc[r.doc_key][0].chunk_id == r.chunk_id
    if facet == "purpose":
        if name.is_test:
            return 3 if re.search(r"\bwhat is\b.*\btest\b|used for", section, re.I) else 0
        return 1 if first else 0
    if facet == "definition":
        if _asks_other(section, facet, name.is_test) or _NOT_ITSELF.search(section):
            return 0
        if re.search(r"^(what (is|are|does)|about|overview|definition|key facts)\b", section, re.I):
            return 2 if name.is_test else 3
        return 2 if first and not _asks_other(name.facet_text, facet, name.is_test) else 0
    if name.is_test and facet != "tests":
        return 0
    if facet == "tests" and re.search(r"\b(harms?|benefits?|risks?)\b", section, re.I):
        return 0                                  # what screening may harm is not how the condition is found
    if FACETS[facet][1].search(section):
        return 3
    if _asks_other(section, facet):
        return 0
    if not named:
        return 0
    return 2 if FACETS[facet][1].search(name.facet_text) else 1


def _clean(units: list[Unit], allowed) -> list[Unit]:
    out = []
    for u in units:
        if _FURNITURE.search(u.text) or not allowed(u.text):
            continue
        items = [x for x in u.items if allowed(x) and not _FURNITURE.search(x)]
        if u.items and (not items or len(u.items) == 1 and _SEVERAL.search(u.text)):
            continue                              # "one of three options: hemodialysis": the list was cut off
        out.append(Unit(u.text, items, u.more or len(items) < len(u.items)))
    return out


def _lead(units: list[Unit], facet: str, asked: Asked, allowed, fit: int, known, named: bool, heading: bool) -> list[Unit]:
    """The start of the passage: from the first sentence that says what was asked, at most three units."""
    units = _clean(units, allowed)
    says = [i for i, u in enumerate(units) if _says(facet, u.text)] or [
        i for i, u in enumerate(units) if _says(facet, u.shown())]
    if facet == "definition":
        says = [i for i, u in enumerate(units) if defines(u.text, asked)]
        if not says and named and units and (heading or _BARE.match(units[0].text) or _part_of_name(units[0].text, asked)):
            says = [0]                                # under its title: "An infection in any part of the urinary system."
        elif not says and named:                      # no definition: what the page of that name first says of it
            says = [i for i, u in enumerate(units) if mentions(u.text, asked, known)][:1]
    elif facet == "importance":
        says = [i for i in says if mentions(units[i].text, asked, known)] or says
    elif fit == 1:
        says = [i for i in says if _says(facet, units[i].text) and mentions(units[i].text, asked, known)]
    if asked.main and facet == "causes":
        says = [i for i in says if _MAIN_CAUSE.search(units[i].text)] or says
    if not says and (fit < 3 or facet == "definition" or not units):
        return []
    start = says[0] if says else 0
    while start and (_LEANS_BACK.match(units[start].text) or re.search(r"\bis when (that|this)\b", units[start].text)):     # "They think that ..." needs the sentence before it
        start -= 1
    if fit == 1:
        return [units[start]]
    out: list[Unit] = []
    count = 0
    for u in units[start:]:
        n = len(u.shown().split())
        if out and (count + n > MAX_WORDS or len(out) == 3):
            break
        out.append(u)
        count += n
        if u.items and count > 25:
            break
    if facet in _LISTED and not any(u.items for u in out):      # the list that answers may follow the introduction
        listed = next((u for u in units[start:] if u.items and _says(facet, u.text)), None)
        if listed:
            out = [out[0], listed]
    return out
