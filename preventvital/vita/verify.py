"""
Verification of model-drafted VITA sentences (Phase 11). Deterministic; never calls a model.

Every sentence must cite what it relies on, and only one kind of source:
  [E3]    an approved evidence passage retrieved in this turn -> the existing claim verifier
          (`knowledge.answer.verify_sentence`: citation exists, term support in one passage, numbers, units,
          negation, population, prohibited content, Phase 9B semantic checks)
  [T1.2]  a fact returned by a tool in this turn -> `verify_fact_sentence` below
A sentence with no citation, an unknown citation or both kinds is dropped.

`verify_fact_sentence` accepts a sentence about the user's own records only if
  * every number in it (values, components, dates, counts) is a value, component, unit or date of a cited fact,
    written as the tool returned it (Decimal-equal: "126" == "126.0"; "125" != "126")
  * every cited fact whose value appears is followed by the fact's own unit when it has one
  * any calendar date it states is the date of a cited fact
  * it does not judge, diagnose, predict or advise treatment (normal/abnormal, high/low, healthy, risk of, you have
    <condition>, dose, start/stop medicine, ...): VITA does not classify results; a model never does either
  * self-reported history is described as reported, never as a diagnosis
  * a missing fact is never given a value (a missing item has no value to cite)
Post-fix changes after the frozen initial evaluation (docs/evaluation/PHASE11_LLM_EVALUATION.md):
  * a timestamp copied exactly from a cited fact counts as that fact's date (its clock digits are not values)
  * a cited fact's own unit ("mg/dL") is not read as a dose by the dosage pattern
  * numbers of a printed reference range are accepted only when the sentence says it is quoting a range
  * model reasoning (<thought> blocks, sentences about the user, the tools or the model's own instructions) is
    removed or dropped before any sentence is verified
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from ..knowledge import answer as kanswer

E_MARK = re.compile(r"\[E(\d{1,2})\]")
T_MARK = re.compile(r"\[(T\d{1,2}\.\d{1,3})\]")
ANY_MARK = re.compile(r"\[(?:E\d{1,2}|T\d{1,2}\.\d{1,3})\]")
_NUM = re.compile(r"(?<![\w.])[-+]?\d+(?:\.\d+)?")
_ISO_DATE = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
# An ISO timestamp as a tool returned it ("2026-12-03T02:30:00+00:00"): its clock digits are not values.
_ISO_STAMP = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2})[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?(?!\d)")
_RANGE_WORDS = re.compile(r"\b(reference|range|interval|limits?)\b", re.I)
_MONTHS = "january february march april may june july august september october november december".split()
_TEXT_DATE = re.compile(r"\b(\d{1,2})\s+(" + "|".join(_MONTHS) + r"|" + "|".join(m[:3] for m in _MONTHS)
                        + r")\.?,?\s+(\d{4})\b|\b(" + "|".join(_MONTHS) + r"|" + "|".join(m[:3] for m in _MONTHS)
                        + r")\.?\s+(\d{1,2}),?\s+(\d{4})\b", re.I)

JUDGEMENT = re.compile(
    r"\b(normal|abnormal|healthy|unhealthy|high(?![- ](?:density|blood pressure|cholesterol))|higher|"
    r"low(?!-density)|lower|elevated|raised|borderline|"
    r"optimal|ideal|good|bad|poor|excellent|concerning|worrying|alarming|dangerous|safe|unsafe|fine|okay|"
    r"in range|out of range|within range|outside (?:the )?range|at risk|risk of|likely|unlikely|probab\w*|"
    r"diagnos\w*|you have (?:diabetes|hypertension|heart disease|prediabetes|anaemia|anemia)|you are (?:diabetic|"
    r"hypertensive|obese|overweight|underweight)|should (?:start|stop|increase|reduce|take)|dose|dosage|"
    r"mg\s+(?:daily|twice)|prescri\w*|improv\w*|worsen\w*|deteriorat\w*|better|worse)\b", re.I)
_REPORTED = re.compile(r"\b(report(?:ed)?|you (?:said|told|recorded|entered|noted))\b", re.I)
_UNIT_ALIAS = {"cel": ("°c", "celsius", "degrees c"), "/min": ("per minute", "/min", "beats per minute", "bpm",
                                                               "breaths per minute"),
               "kg/m2": ("kg/m2", "kg/m²"), "mmhg": ("mmhg", "mm hg"), "%": ("%", "percent", "per cent")}


@dataclass
class FactVerdict:
    ok: bool
    reason: str | None = None
    facts: list[str] | None = None


def _dec(x) -> Decimal | None:
    try:
        return Decimal(str(x).replace(",", ""))
    except (InvalidOperation, ValueError):
        return None


def _date_tokens(d: str | None) -> set[str]:
    if not d:
        return set()
    m = _ISO_DATE.search(d)
    return {m.group(1), m.group(2), m.group(3), str(int(m.group(2))), str(int(m.group(3)))} if m else set()


def _fact_numbers(f: dict) -> set[Decimal]:
    vals = [f.get("value"), f.get("from_value"), f.get("to_value"), f.get("latest_value")]
    vals += list((f.get("components") or {}).values())
    out: set[Decimal] = set()
    for v in vals:
        for n in _NUM.findall(str(v or "")):
            d = _dec(n)
            if d is not None:
                out.add(d)
                out.add(abs(d))
    for key in ("date", "from_date", "to_date", "latest_at"):
        for t in _date_tokens(f.get(key)):
            out.add(Decimal(t))
    for n in _NUM.findall(str(f.get("unit") or "")):  # "kg/m2", "of 100"
        out.add(Decimal(n))
    return out


def _fact_stamps(f: dict) -> set[str]:
    return {str(f.get(k)) for k in ("date", "from_date", "to_date", "latest_at") if f.get(k)}


def _strip_stamps(body: str, cited: list[dict]) -> str:
    """Replace a timestamp copied exactly from a cited fact by its date, so its clock digits are not read as values.
    A timestamp that no cited fact holds is left as it is and fails the number check."""
    stamps = set().union(*(_fact_stamps(f) for f in cited)) if cited else set()
    return _ISO_STAMP.sub(lambda m: m.group(1) if m.group(0) in stamps else m.group(0), body)


def _strip_units(body: str, cited: list[dict]) -> str:
    """Remove the cited facts' own units ("mg/dL") before the dosage check, which reads "138 mg" as a dose. A unit
    no cited fact has ("500 mg") stays and is still caught."""
    for u in sorted({str(f.get("unit")) for f in cited if f.get("unit")}, key=len, reverse=True):
        if "/" in u or u.lower() not in ("mg", "mcg", "ml", "g", "units", "unit"):
            body = re.sub(re.escape(u), " ", body, flags=re.I)
    return body


def _range_numbers(f: dict) -> set[Decimal]:
    out: set[Decimal] = set()
    for n in _NUM.findall(str(f.get("reference_range_as_printed") or "")):
        d = _dec(n)
        if d is not None:
            out.add(abs(d))
    return out


def _sentence_dates(body: str) -> list[tuple[int, int, int]]:
    out = [(int(y), int(m), int(d)) for y, m, d in _ISO_DATE.findall(body)]
    for g in _TEXT_DATE.findall(body):
        if g[0]:
            day, mon, year = g[0], g[1], g[2]
        else:
            mon, day, year = g[3], g[4], g[5]
        mi = next(i for i, m in enumerate(_MONTHS) if m.startswith(mon.lower()[:3])) + 1
        out.append((int(year), mi, int(day)))
    return out


def _fact_dates(f: dict) -> set[tuple[int, int, int]]:
    out = set()
    for key in ("date", "from_date", "to_date", "latest_at"):
        m = _ISO_DATE.search(str(f.get(key) or ""))
        if m:
            out.add((int(m.group(1)), int(m.group(2)), int(m.group(3))))
    return out


def _unit_present(unit: str, body: str) -> bool:
    low = body.lower()
    u = unit.lower()
    return u in low or any(a in low for a in _UNIT_ALIAS.get(u, ()))


def verify_fact_sentence(sentence: str, facts: dict[str, dict]) -> FactVerdict:
    ids = T_MARK.findall(sentence)
    if not ids:
        return FactVerdict(False, "no_citation")
    if any(i not in facts for i in ids):
        return FactVerdict(False, "invalid_citation")
    cited = [facts[i] for i in ids]
    body = _strip_stamps(ANY_MARK.sub("", sentence).strip(), cited)
    if kanswer._EMAIL.search(body) or kanswer._PHONE.search(body) or kanswer._URL.search(body):
        return FactVerdict(False, "personal_data")
    if kanswer._DOSE.search(_strip_units(body, cited)) or any(p.search(body) for p in kanswer._PROHIBITED_OUTPUT):
        return FactVerdict(False, "prohibited_content")
    if JUDGEMENT.search(body):
        return FactVerdict(False, "judgement_or_diagnosis")
    allowed: set[Decimal] = set()
    for f in cited:
        allowed |= _fact_numbers(f)
        # A printed reference range may be quoted only as a range ("reference range < 100"), never as a value.
        if _RANGE_WORDS.search(body):
            allowed |= _range_numbers(f)
    for n in _NUM.findall(body):
        d = _dec(n)
        if d is None or (d not in allowed and abs(d) not in allowed):
            return FactVerdict(False, "unsupported_number")
    dates = set().union(*(_fact_dates(f) for f in cited))
    for dt in _sentence_dates(body):
        if dt not in dates:
            return FactVerdict(False, "unsupported_date")
    for f in cited:
        v = str(f.get("value") or "")
        if v and _NUM.search(v) and f.get("unit") and any(_dec(n) in {_dec(x) for x in _NUM.findall(v)}
                                                          for n in _NUM.findall(body)):
            unit = str(f["unit"])
            if unit.startswith("on a ") or unit.startswith("of "):
                continue
            if not _unit_present(unit, body):
                return FactVerdict(False, "unit_missing")
        if f.get("verification_status") == "user_reported_not_a_confirmed_diagnosis" and not _REPORTED.search(body):
            return FactVerdict(False, "self_report_as_fact")
    return FactVerdict(True, None, sorted(set(ids)))


# Some models (observed: gemma-4-31b-it) write their reasoning into the answer inside <thought>...</thought>.
# Reasoning is never shown: closed blocks are removed, everything before a stray closing tag is removed, and
# everything after an unclosed opening tag is removed. Any sentence that still talks about the conversation itself
# (the user, the tools, "I must ...") or carries markup is dropped as `model_reasoning`.
_REASONING_TAGS = r"(?:thought|thoughts|think|thinking|reasoning|reflection|analysis|scratchpad)"
_REASONING_BLOCK = re.compile(r"<\s*" + _REASONING_TAGS + r"\b[^>]*>.*?<\s*/\s*" + _REASONING_TAGS + r"\s*>",
                              re.I | re.S)
_REASONING_CLOSE = re.compile(r"<\s*/\s*" + _REASONING_TAGS + r"\s*>", re.I)
_REASONING_OPEN = re.compile(r"<\s*" + _REASONING_TAGS + r"\b[^>]*>", re.I)
_META = re.compile(r"<[^>]{1,40}>|`|\b(?:the user(?:'s)? (?:is asking|asks|asked|wants|question)|the tool\b|tool "
                   r"(?:output|result|call|returned)|the system prompt|the rules?\b|fact id|"
                   r"i (?:must|should|need to|will|have to|cannot say|can't say)|let me|my instructions)", re.I)


def strip_reasoning(text: str) -> tuple[str, bool]:
    """The draft without any reasoning block, and whether something was removed."""
    t = _REASONING_BLOCK.sub(" ", text or "")
    closes = list(_REASONING_CLOSE.finditer(t))
    if closes:
        t = t[closes[-1].end():]
    m = _REASONING_OPEN.search(t)
    if m:
        t = t[:m.start()]
    return t.strip(), t.strip() != (text or "").strip()


_SPACE_PUNCT = re.compile(r"\s+([.,;:!?])")


def clean(sentence: str) -> str:
    return _SPACE_PUNCT.sub(r"\1", ANY_MARK.sub("", sentence)).strip()


def verify_draft(text: str, evidence: dict[int, kanswer.Evidence], facts: dict[str, dict], *,
                 max_sentences: int = 6) -> tuple[list[dict], dict[str, int]]:
    """Accepted sentences ({text, citations (evidence n), facts (fact ids)}) and drop counts by reason."""
    kept: list[dict] = []
    dropped: dict[str, int] = {}

    def drop(reason: str) -> None:
        dropped[reason] = dropped.get(reason, 0) + 1

    text, removed = strip_reasoning(text)
    if removed:
        drop("model_reasoning_removed")
    for sent in kanswer.split_sentences(text or "")[: max_sentences * 2]:
        if _META.search(ANY_MARK.sub("", sent)):
            drop("model_reasoning")
            continue
        has_e, has_t = bool(E_MARK.search(sent)), bool(T_MARK.search(sent))
        if has_e and has_t:
            drop("mixed_citation")
            continue
        if has_e:
            v = kanswer.verify_sentence(E_MARK.sub(lambda m: f"[{m.group(1)}]", sent), evidence)
            if v.ok:
                kept.append({"text": clean(sent), "citations": v.citations, "facts": []})
            else:
                drop(v.reason or "unsupported_claim")
        elif has_t:
            fv = verify_fact_sentence(sent, facts)
            if fv.ok:
                kept.append({"text": clean(sent), "citations": [], "facts": fv.facts})
            else:
                drop(fv.reason or "unsupported_claim")
        else:
            drop("no_citation")
    return kept[:max_sentences], dropped
