"""
How a question is worded, apart from what it is about (VITA remediation).

"hi, can you tell me about coronary artery disease in simple words?", "coronary artery disease" and "What is coronary
artery disease?" ask the same. Only the last wording reached the careful choice of a passage (`passages`); the others were
answered with any sentence that shared a word with the question, so an answer could quote pages about other conditions.
`plain_question` gives the plain wording. `corrected` repairs a misspelled word only when one word of the names in the
library is that close. Fixed rules, no model; emergency and safety checks run on the person's own words before this.
"""
from __future__ import annotations

import re

_GREETING = r"(?:hi+|hello+|hey+|namaste|namaskar|good\s+(?:morning|afternoon|evening|day)|greetings|dear)"
_NAME = r"(?:\s+(?:there|vita|medibot|doctor|doc|all|everyone))?"
_OPENING = re.compile(rf"^\s*(?:{_GREETING}{_NAME}|(?:ok(?:ay)?|thanks|thank\s+you|great|please|sorry|well|so))(?:\s*[,.!:;-]+\s*|\s+)", re.I)

_TALK: tuple[tuple[str, re.Pattern], ...] = tuple((k, re.compile(rf"^(?:{p})$", re.I)) for k, p in (
    ("greeting", rf"{_GREETING}{_NAME}|(?:nice|good|pleased) to meet you"),
    ("wellbeing", r"how are you(?: doing)?(?: today)?|how(?: i|')?s it going|how do you do|what(?: i|')?s up"),
    ("thanks", r"(?:ok(?:ay)? )?(?:many )?(?:thanks|thank you|thankyou|thx|dhanyavaad|dhanyavad)(?: (?:so much|very much|a lot|again|vita|for (?:your|the) help))*"),
    ("goodbye", r"(?:good ?bye|bye(?: bye)?|see you(?: later| soon)?|good ?night|take care)(?: vita)?"),
    ("acknowledgement", r"ok(?:ay)?|cool|great|fine|got it|i see|alright|all right|sure|nice|yes|no|understood"),
    ("identity", r"(?:who|what) are you|what(?: i|')?s your name|are you (?:an? )?(?:(?:real )?(?:doctor|person|human)|robot|bot|ai|machine)|"
                 r"(?:tell me )?about you(?:rself)?|tell me about yourself|what is vita|who is vita"),
    ("capability", r"help(?: me)?|what can you do(?: for me)?|how (?:can|do) you help(?: me)?|what can i ask(?: you)?|how does this work|"
                   r"how do i use (?:this|you|vita)|(?:can|could) you help(?: me)?|what do you do"),
))


def _bare(text: str) -> str:
    return " ".join(re.sub(r"[^\w' ]+", " ", text.replace("’", "'")).split())


def without_opening(question: str) -> str:
    """The question after "hi," / "thanks, but": unchanged when nothing would be left."""
    q = question.strip()
    for _ in range(3):
        rest = _OPENING.sub("", q, count=1)
        if rest == q or not _bare(rest):
            break
        q = rest
    return re.sub(r"^(?:but|and|so)\s+", "", q, flags=re.I)


def small_talk(message: str) -> str | None:
    """The kind of a message that holds a greeting or a question about VITA and nothing else; None for everything else."""
    for text in (_bare(message), _bare(without_opening(message))):
        for kind, rx in _TALK:
            if rx.match(text):
                return kind
    return None


_ASK = re.compile(r"^(?:(?:can|could|would|will) you\s+(?:please\s+)?|please\s+|kindly\s+|i\s+(?:want|need|would like|'d like)\s+to\s+(?=know|learn|understand))", re.I)
_ABOUT = re.compile(r"^(?:tell me(?: more| something)? about|explain(?: to me)?(?: about)?|describe|define|what do you mean by|what is meant by|"
                    r"(?:give me |any )?(?:some |more )?(?:information|info|details)(?: on| about)|(?:know|learn|understand)(?: more)? about|"
                    r"understand|talk(?: to me)? about)\s+", re.I)
_TAIL = re.compile(r"[\s,]*\b(?:to me|for me|please|(?:explained )?(?:in|with|using) (?:very |more )?(?:simple|plain|easy|short|brief|detail\w*|layman'?s?)"
                   r"(?: (?:words?|terms?|language|english|detail))?|(?:explained )?(?:simply|briefly)|explained|in detail|meaning|overview|definition)\s*$", re.I)
_MEANS = re.compile(r"^what does (?P<x>.+?) mean$", re.I)
_FACET_END = re.compile(r"^(?P<x>.+?)\s+(?P<f>warning signs|signs and symptoms|symptoms?|signs|causes|treatments?|types|complications)$", re.I)
_FACET_TEXT = {"symptom": "symptoms", "warning signs": "signs", "treatments": "treatment"}
# A bare name: no verb, question word, pronoun or second thing.
_NOT_BARE = re.compile(r"\b(what|which|who|when|where|why|how|is|are|was|were|do|does|did|can|could|should|will|would|has|have|had|i|my|me|we|you|your|"
                       r"he|she|his|her|they|if|or|vs|versus|and|with|without|for|in|on|of|to|from|after|before|during|not|no|about|need|want|feel\w*|"
                       r"get|got|take|taking|eat|test|tests|range|ranges|level|levels|score|report|reports|diet|foods?|help\w*|lower|reduce|prevent\w*|"
                       r"treating|because|cures?|best|worst|normal)\b", re.I)


# Everyday wordings of a question about one part of one condition (AI-01). Only the search reads the result: the checks for
# emergencies, refusals and false claims see the words of the person, before this.
_HAVE = r"(?:have|has|had|got)(?: got)?"
_WORDINGS: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(rf"^(?:{p})$", re.I), out) for p, out in (
    (r"how (?:do|does|can|did) (?:people|someone|somebody|a person|you|we|i|one) (?:get|develop|catch) (?P<x>.+)", "What are the causes of {}?"),
    (r"(?:who|what kind of people) (?:gets?|can get|develops?) (?P<x>.+)|who is (?:at risk (?:of|for)|more likely to get|likely to get) (?P<y>.+)",
     "What are the risk factors for {}?"),
    (rf"how (?:do|can|would|will) (?:i|you|we|someone|people) (?:tell|know|find out|recogni[sz]e) (?:if|whether|that) (?:i|you|we|they|someone) (?:{_HAVE}) (?P<x>.+)",
     "What are the symptoms of {}?"),
    (r"(?:is|are) (?P<x>.+?) (?:very |really |so )?(?:serious|dangerous|harmful)|how (?:serious|dangerous|harmful) (?:is|are) (?P<y>.+)|why (?:is|are) (?P<z>.+?) (?:dangerous|harmful)",
     "What are the complications of {}?"),
    (r"how (?:is|are|do doctors|can doctors|does a doctor) (?:(?:detect|find|check for|confirm|test for|identify) )?(?P<x>.+?)(?: (?:detected|found|checked|confirmed|identified|tested))?"
     r"|(?:which|what) (?:tests?|blood tests?) (?:is|are) (?:done|used|needed) (?:for|to (?:detect|find|confirm|check for)) (?P<y>.+)", "How is {} diagnosed?"),
    (r"how (?:to|can (?:i|you|we|people|one)|do (?:i|you|we|people)) (?:avoid|prevent|stop getting|keep from getting) (?:getting )?(?P<x>.+)", "How can you prevent {}?"),
    (r"how (?:can|is|are|do (?:i|you|people)) (?:control|manage)?\s*(?P<x>.+?) (?:be )?(?:controlled|managed)", "How is {} treated?"),
    (r"what (?:should|can|do) (?:people|someone|a person|patients?|i|you|we) (?:with|who have) (?P<x>.+?) eat|what (?:should|can) (?:i|you|we) eat (?:with|if (?:i|you|we) have) (?P<y>.+)",
     "What is the diet for {}?"),
    (r"what happens (?:in|with|when (?:you|people|someone) (?:have|has|get|gets)) (?P<x>.+)", "What is {}?"),
))
_CHECKED = re.compile(r"\b(detect|find|found|check|confirm|test|identif)", re.I)


def _worded(q: str) -> str | None:
    for rx, out in _WORDINGS:
        m = rx.match(q)
        if m is None or (out.endswith("diagnosed?") and not _CHECKED.search(q)):
            continue
        x = re.sub(r"^(?:an?|the)\s+", "", next(g for g in m.groups() if g), flags=re.I)
        return None if _NOT_BARE.search(x) or re.search(r"\b(it|this|that|these|those|better|worse|well|sick|ill|older?)\b|,", x, re.I) or len(x.split()) > 5 else out.format(x)
    return None


def plain_question(question: str) -> str:
    """The same question in the wording the passage choice reads; other questions come back as they were."""
    q = without_opening(question).strip().rstrip("?.! ").strip()
    for _ in range(3):
        q = _ASK.sub("", q)
    if worded := _worded(q):
        return worded
    m = _MEANS.match(q)
    q = f"explain {m.group('x')}" if m else q
    lead = _ABOUT.match(q)
    rest = q[lead.end():] if lead else q
    trimmed = rest
    for _ in range(3):
        trimmed = _TAIL.sub("", trimmed).strip()
    if lead is None and trimmed != rest and re.match(r"^(what|how|why|which)\b", trimmed, re.I):
        return trimmed + "?"
    if lead and re.match(r"^(what|how|why)\b", trimmed, re.I):
        inside = re.sub(r"^(what|how|why) (.+?) (is|are)$", r"\1 \3 \2", trimmed, flags=re.I)      # "explain what asthma is"
        return inside + "?"
    name = re.sub(r"^(?:an?|the)\s+", "", trimmed, flags=re.I)
    if not name or not (lead or trimmed != rest or not _NOT_BARE.search(name)):
        return without_opening(question)
    part = _FACET_END.match(name)
    of = re.match(r"^(?:the\s+)?(?P<f>warning signs|signs and symptoms|symptoms?|signs|causes|treatments?|types|complications) of (?P<x>.+)$", name, re.I)
    part = of or part
    if part and not _NOT_BARE.search(part.group("x")):
        f = part.group("f").lower()
        verb = "is" if f.startswith("treatment") else "are"
        return f"What {verb} the {_FACET_TEXT.get(f, f)} of {part.group('x')}?"
    if _NOT_BARE.search(name) or len(name.split()) > 6:
        return without_opening(question)
    return f"What is {name}?"


def _close(a: str, b: str, most: int = 1) -> bool:
    """At most `most` letters added, left out, changed or swapped with their neighbour. One by default: "hypotension" and
    "hypertension" are two apart and must never be taken for each other."""
    if abs(len(a) - len(b)) > most:
        return False
    before: list[int] = []
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        now = [i]
        for j, y in enumerate(b, 1):
            cost = min(row[j] + 1, now[j - 1] + 1, row[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, before[j - 2] + 1)
            now.append(cost)
        before, row = row, now
        if min(row) > most:
            return False
    return row[-1] <= most


# AI-04 (CAND-03): names of medicines can differ by one letter, so a repaired word is never used when either form may be
# one. The list only makes the assistant ask more often; it is no list of medicines.
_MEDICINE_NAMES = frozenset("""amlodipine aspirin atenolol atorvastatin azithromycin bisoprolol carvedilol cetirizine ciprofloxacin
    clopidogrel combiflam crocin diclofenac digoxin doxycycline eltroxin empagliflozin escitalopram fluoxetine furosemide glimepiride
    gliclazide ibuprofen insulin levothyroxine losartan metformin methotrexate metoprolol naproxen omeprazole pantoprazole paracetamol
    prednisolone ramipril rosuvastatin salbutamol sertraline telmisartan thyronorm thyroxine tramadol warfarin""".split())
_MEDICINE_ENDING = re.compile(r"\w{3,}(?:pril|sartan|olol|statins?|formin|gliptin|gliflozin|glitazone|thiazide|mycin|cillin|cycline|floxacin|"
                              r"[cn]azole|prazole|dipine|parin|xaban|grel|triptan|zepam|zolam|prednisolone|oxetine|triptyline|mab|vir)$")


def medicine_doubt(changes: list[tuple[str, str]]) -> tuple[str, str] | None:
    """The first repaired word of which the typed or the assumed form may be the name of a medicine."""
    for typed, read in changes:
        if any(_MEDICINE_ENDING.match(w) or any(_close(w, n) for n in _MEDICINE_NAMES) for w in (typed.lower(), read.lower())):
            return typed, read
    return None


def corrected(question: str, names: set[str], count) -> tuple[str, list[tuple[str, str]]]:
    """(question, [(as typed, as read)]). `names`: words of the names of conditions and tests; `count(word)`: how many
    passages hold it. A word the library uses is never changed (a source may hold one or two misprints). When two names
    are equally close, the one used at least five times as often is meant, and otherwise nothing is changed."""
    changes: list[tuple[str, str]] = []

    def fix(m: re.Match) -> str:
        w = m.group(0)
        low = w.lower()
        if len(low) < 5 or low in names or count(low) > 2:
            return w
        near = sorted((n for n in names if len(n) > 4 and n[0] == low[0] and _close(low, n)), key=lambda n: (-count(n), n))
        if not near or (len(near) > 1 and count(near[0]) < 5 * count(near[1])):
            return w
        changes.append((w, near[0]))
        return near[0]

    return re.sub(r"[A-Za-z]+", fix, question), changes
