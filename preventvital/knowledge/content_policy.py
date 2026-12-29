"""
One clinical content release policy for every place that serves medical text (audit package 1, AUD-02-003).

Decision of the project owner: neither MediBot nor VITA may serve unreviewed medical content in production. This module
is the only place that decides it. MediBot (chat, symptom checker, content lists, saved chats), VITA (answers, saved
conversations), the knowledge API and the body pages all ask here. It reuses the existing records and adds no approval
of its own:

  * the release gates of a capability       (assurance.gates, `ReleaseGateDecision`)
  * the clinical review of one exact entry  (`KnowledgeDocument`, one per MediBot entry since PR 8)
  * the clinical review of one exact statement of the cardiac arrest pathway (`KnowledgeClaim`)

In production a text is released only when ALL are true:
  1. every required gate of the capability that owns it has a current `passed` decision, and
  2. the entry itself is active and approved by a named reviewer, the approval is complete, belongs to exactly this
     wording (checksum), and is not older than CLINICAL_APPROVAL_MAX_AGE_DAYS, and
  3. two independent reviewers with a verified qualification approved exactly this content (assurance/dual_review.py). An
     approval that one clinician recorded alone, also from before, releases nothing.
Approval of a source never opens a gate and an open gate never approves a source. Anything missing, invalid, expired or
revoked, and any error while reading these records, means "not released".

Always available, without sign-in and whatever the state above: recognising an emergency, the 112 and Tele-MANAS
contacts, and the refusals. First-aid instructions and the CPR steps are medical content and follow the rule.

Development, testing and research configurations are unchanged: every function here is then a no-op.
Technical enforcement is not clinical approval. Nothing here records or implies a review.
"""
from __future__ import annotations

import hashlib
import json
import logging
import threading
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session, object_session

from medical_safety import SafetyPart, safety_of
from medical_safety import replies as rg
from medical_safety.emergency_rules import EMERGENCY_NUMBER_INDIA, RULES

from ..core.approvals import time_problem
from ..core.environment import is_production
from ..core.errors import ApiError
from ..assurance import dual_review
from ..assurance.gates import release_problem

log = logging.getLogger(__name__)

CHAT, ANSWERS, PERSONAL = "medibot_general_chat", "knowledge_rag_answers", "vita_personalization"
PATHWAY_REF = "arrest-pathway"

# Section of the MediBot knowledge base -> kind used in the review record key (knowledge.importers).
SECTIONS = {"conditions": "condition", "medications": "medication", "first_aid": "first_aid", "glossary": "glossary",
            "faqs": "faq", "health_tips": "tip"}

WITHHELD_TITLE = "This information has not been released"
WITHHELD_TEXT = ("In this service, health information is shown only after a clinician has reviewed it. Nothing that has been "
                 "reviewed and released matches your question.")
WITHHELD_NEXT = "For a personal medical concern, please ask a doctor or pharmacist."
STORED_TEXT = ("This saved reply is not shown. The health information in it is not reviewed and released, or its "
               "approval has ended.")
OPERATOR_TEXT = (f"Put the phone on speaker, stay on the line and follow the {EMERGENCY_NUMBER_INDIA} operator's "
                 "instructions. If the person is not breathing normally, say so at once: the operator can guide you.")


# ------------------------------------------------------------------------------------------------ rules
def enforced(cfg: dict) -> bool:
    return is_production(cfg)


def approval_problem(row, cfg: dict) -> str | None:
    """Why the clinical review recorded on a document or claim does not release it (production), else None."""
    if not enforced(cfg):
        return None
    if row is None:
        return "approval_missing"
    if getattr(row, "status", "active") != "active":
        return "not_active"
    if row.review_status != "approved":
        return "not_approved"
    if not (row.reviewer_user_id and (row.reviewer_name or "").strip() and row.reviewed_at):
        return "approval_incomplete"
    recorded = getattr(row, "ingested_at", None) or getattr(row, "created_at", None)
    late = time_problem(row.reviewed_at, cfg, not_before=recorded)
    if late:
        return "approval_date_invalid" if late == "invalid" else "approval_expired"
    from .eligibility import load_state
    if getattr(row, "doc_key", None) and not load_state().eligible((row.extra or {}).get("source_id")):
        return "source_not_eligible"
    return dual_problem(row, cfg)


def _chunk_ids(s: Session, doc) -> list[str]:
    """The passages of a document in order. An id contains the digest of its passage. Read once per request for all."""
    from .models import KnowledgeChunk, KnowledgeDocument
    known = s.info.setdefault("pv_passages", {})
    if doc.id not in known:
        q = select(KnowledgeChunk.document_id, KnowledgeChunk.id).join(
            KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id).where(
            (KnowledgeDocument.id == doc.id) | ((KnowledgeDocument.status == "active") & (KnowledgeDocument.review_status == "approved")))
        known[doc.id] = []
        fresh: dict[str, list[str]] = {}
        for did, cid in s.execute(q.order_by(KnowledgeChunk.document_id, KnowledgeChunk.seq)):
            fresh.setdefault(did, []).append(cid)
        known.update(fresh)
    return known[doc.id]


def document_digest(s: Session, doc) -> str:
    """What two reviewers approve: the source file, everything a reader is told about it, and every passage."""
    return dual_review.digest_of({
        "source": doc.checksum, "title": doc.title, "organization": doc.organization, "url": doc.source_url,
        "published": doc.publication_date, "guideline_version": doc.guideline_version, "license": doc.license,
        "category": doc.category, "language": doc.language, "extra": doc.extra, "passages": _chunk_ids(s, doc)})


def claim_digest(claim) -> str:
    return dual_review.digest_of({"key": claim.claim_key, "statement": claim.statement, "source": claim.source_id,
                                  "location": claim.location, "type": claim.claim_type})


def dual_problem(row, cfg: dict) -> str | None:
    """RB-2: in production two independent, verified reviewers must have approved exactly this content."""
    if not enforced(cfg):
        return None
    s = object_session(row)
    if s is None:
        return "dual_approval_unreadable"
    if getattr(row, "doc_key", None):
        return dual_review.problem(s, cfg, "document", row.doc_key, row.version, document_digest(s, row))
    return dual_review.problem(s, cfg, "claim", row.claim_key, 1, claim_digest(row))


def require_dual(row, cfg: dict) -> None:
    """Before a review workflow marks a text as approved in production."""
    if (s := object_session(row)) is not None:
        s.info.pop("pv_passages", None)
        dual_review.forget(s)
    if why := dual_problem(row, cfg):
        raise ApiError(409, why, "Two independent, verified reviewers have to approve exactly this content first.")


def _document_subject(s: Session, key: str, version: int | None):
    from .models import KnowledgeDocument
    q = select(KnowledgeDocument).where(KnowledgeDocument.doc_key == key, KnowledgeDocument.status == "active")
    doc = s.scalars(q if version is None else q.where(KnowledgeDocument.version == version)).first()
    if doc is None:
        return None
    s.info.pop("pv_passages", None)
    if any(hashlib.sha256(c.text.encode()).hexdigest() != c.text_sha for c in doc.chunks):
        log.error("a passage of a knowledge document does not match its digest: it cannot be reviewed")
        return None
    return dual_review.Subject("document", key, doc.version, document_digest(s, doc), doc.title, {
        "title": doc.title, "organization": doc.organization, "source_url": doc.source_url, "license": doc.license,
        "publication_date": doc.publication_date, "guideline_version": doc.guideline_version, "language": doc.language,
        "source_checksum": doc.checksum, "passages": [{"section": c.section, "page": c.page, "text": c.text} for c in doc.chunks]},
        (doc.ingested_by,) if doc.ingested_by else ())


def _claim_subject(s: Session, key: str, version: int | None):
    from .models import KnowledgeClaim
    c = s.scalar(select(KnowledgeClaim).where(KnowledgeClaim.claim_key == key))
    if c is None or version not in (None, 1):
        return None
    return dual_review.Subject("claim", key, 1, claim_digest(c), f"Statement {key}", {
        "statement": c.statement, "source_id": c.source_id, "location": c.location, "topic": c.topic, "type": c.claim_type})


dual_review.register("document", "document", _document_subject)
dual_review.register("claim", "claim", _claim_subject)


def capability_problem(s: Session, cfg: dict, capability: str) -> str | None:
    """The refusal code of the capability's release gates; an error while reading them counts as closed."""
    if not enforced(cfg):
        return None
    try:
        return release_problem(s, cfg, capability)
    except Exception as exc:  # noqa: BLE001 - unreadable approval records are never read as approval
        log.error("release gates of %s could not be read (%s): closed", capability, type(exc).__name__)
        s.rollback()
        return "release_status_unavailable"


def document_problem(s: Session, cfg: dict, doc, capability: str = ANSWERS) -> str | None:
    """Gate and review together: the check for one knowledge document."""
    return capability_problem(s, cfg, capability) or approval_problem(doc, cfg)


def released_documents(s: Session, cfg: dict, docs) -> list:
    """The documents that may be shown or searched. Unchanged list outside production."""
    docs = list(docs)
    if not enforced(cfg):
        return docs
    if capability_problem(s, cfg, ANSWERS):
        return []
    return [d for d in docs if approval_problem(d, cfg) is None]


# ------------------------------------------------------------------------------------------------ MediBot entries
def entry_checksum(entry: dict) -> str:
    """Same value as the review record of the entry (knowledge.importers._doc); keys the engine adds start with _."""
    raw = {k: v for k, v in entry.items() if not k.startswith("_")}
    return hashlib.sha256(json.dumps(raw, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def entry_keys(kb: dict) -> dict[str, tuple[str, dict]]:
    """Review record key -> (section, entry) for every medical entry MediBot can show."""
    out: dict[str, tuple[str, dict]] = {}
    for section, kind in SECTIONS.items():
        for i, e in enumerate(kb.get(section, [])):
            key = e["term"].lower().replace(" ", "-") if kind == "glossary" else \
                f"{kind}-{i + 1:02d}" if kind in ("faq", "tip") else e["id"]
            out[f"medibot-kb/{kind}/{key}"] = (section, e)
    return out


def pathway_digest() -> str:
    from .cardiac_arrest import STEPS
    return hashlib.sha256("\n".join(f"{x.key}:{x.text}" for x in STEPS).encode()).hexdigest()


def _pathway_problem(s: Session, cfg: dict) -> str | None:
    """The CPR steps are shown together or not at all: every step needs its own approval of the current wording."""
    from .cardiac_arrest import STEPS
    from .models import KnowledgeClaim
    rows = {c.claim_key: c for c in s.scalars(select(KnowledgeClaim).where(
        KnowledgeClaim.claim_key.in_([f"arrest_pathway/{x.key}" for x in STEPS])))}
    for x in STEPS:
        row = rows.get(f"arrest_pathway/{x.key}")
        why = approval_problem(row, cfg)
        if why or row.statement != x.text or row.statement_sha != hashlib.sha256(x.text.encode()).hexdigest():
            return why or "wording_changed"
    return None


@dataclass
class ChatRelease:
    """What may be used of the entries for one request in production."""
    safety: SafetyPart                            # the shared safety part over the released entries only
    released: dict[str, str] = field(default_factory=dict)  # review key -> checksum of what is released now
    total: int = 0
    problem: str | None = None                    # gate problem, if that is the reason nothing is released

    @property
    def entries(self) -> int:
        return len([k for k in self.released if k != PATHWAY_REF])


_CACHE_LOCK = threading.Lock()


def _restricted(part: SafetyPart, released: dict[str, str]) -> SafetyPart:
    sig = tuple(sorted(released.items()))
    with _CACHE_LOCK:
        cached = getattr(part, "_released_view", None)
        if cached and cached[0] == sig:
            return cached[1]
        view = part.restricted_to({id(e) for k, (_s, e) in entry_keys(part.kb).items() if k in released})
        part._released_view = (sig, view)  # type: ignore[attr-defined]
        return view


def _read_release(s: Session, cfg: dict, part: SafetyPart) -> tuple[dict[str, str], str | None]:
    from .models import KnowledgeDocument
    released: dict[str, str] = {}
    problem = capability_problem(s, cfg, CHAT)
    if problem is None:
        rows = {d.doc_key: d for d in s.scalars(select(KnowledgeDocument).where(
            KnowledgeDocument.status == "active", KnowledgeDocument.doc_key.like("medibot-kb/%")))}
        for key, (_section, entry) in entry_keys(part.kb).items():
            doc, checksum = rows.get(key), entry_checksum(entry)
            if approval_problem(doc, cfg) is None and doc.checksum == checksum:
                released[key] = checksum
    # The pathway belongs to the grounded-answer capability; the same decision counts for both assistants.
    if capability_problem(s, cfg, ANSWERS) is None and _pathway_problem(s, cfg) is None:
        released[PATHWAY_REF] = pathway_digest()
    return released, problem


def chat_release(s: Session | None, cfg: dict, holder) -> ChatRelease | None:
    """None outside production (nothing is limited there); in production, what is released right now."""
    if not enforced(cfg):
        return None
    part = safety_of(holder)
    try:
        released, problem = _read_release(s, cfg, part)
    except Exception as exc:  # noqa: BLE001 - fail closed; emergencies and contacts do not depend on this
        log.error("clinical release records could not be read (%s): nothing is released", type(exc).__name__)
        try:
            s.rollback()
        except Exception:  # noqa: BLE001
            log.error("release session could not be reset")
        released, problem = {}, "release_status_unavailable"
    return ChatRelease(_restricted(part, released), released, len(entry_keys(part.kb)), problem)


def attach(app, holder, cfg: dict) -> None:
    """Give the shared safety decision (`knowledge.safety.precheck`) access to the current release state."""
    part = safety_of(holder)
    if not enforced(cfg):
        part.content_release = None
        return

    def current() -> ChatRelease:
        from ..core.db import get_session
        try:
            s = get_session()
        except Exception as exc:  # noqa: BLE001
            log.error("no session for the release records (%s): nothing is released", type(exc).__name__)
            s = None
        return chat_release(s, cfg, part)

    part.content_release = current


# ------------------------------------------------------------------------------------------------ responses
def _info(view: ChatRelease, status: str) -> dict:
    return {"policy": "reviewed_content_only", "status": status, "reason": view.problem or (
        "no_released_content" if not view.entries else None), "released": view.entries, "total": view.total}


def _tag(resp: dict, refs: dict[str, str]) -> dict:
    resp["content_refs"] = refs
    return resp


def withheld_response(view: ChatRelease, text: str = WITHHELD_TEXT) -> dict:
    resp = rg.build("content_withheld", WITHHELD_TITLE, [
        rg._para(text), rg._para(WITHHELD_NEXT), rg._warn(rg.NOT_UNDERSTOOD_HELP, "caution")])
    resp["content_release"] = _info(view, "withheld")
    return _tag(resp, {})


def _refs(resp: dict, view: ChatRelease) -> dict[str, str] | None:
    """The released entries a response shows; None when that cannot be told (it is then not shown again later)."""
    keys = {k: v for k, v in entry_keys(view.safety.kb).items() if k in view.released}
    kind, ref = resp.get("type"), resp.get("ref")
    if kind in FIXED_TYPES and not ref:
        found: list[str] = []
    elif kind in ("condition", "medication", "first_aid", "safety", "emergency") and ref:
        found = [k for k in keys if k.rsplit("/", 1)[-1] == ref and (
            kind in ("safety", "emergency") or k.split("/")[1] == kind)]
        if not found:
            return None
    elif kind == "first_aid":
        found = [k for k in keys if k.split("/")[1] == "first_aid"]
    elif kind == "tips":
        found = [k for k in keys if k.split("/")[1] == "tip"]
    elif kind in ("glossary", "faq"):
        name = "term" if kind == "glossary" else "question"
        found = [k for k, (sec, e) in keys.items() if sec in ("glossary", "faqs") and e.get(name) == resp["title"]]
        if not found:
            return None
    elif kind == "symptom_check":
        shown = {c["id"] for b in resp["blocks"] if b.get("kind") == "conditions" for c in b["items"]}
        found = [f"medibot-kb/condition/{c}" for c in sorted(shown)]
        if not set(found) <= set(keys):
            return None
    else:
        return None
    return {k: view.released[k] for k in found}


# Types whose text is fixed: small talk, refusals, emergency contacts. They hold no knowledge-base entry unless `ref`.
FIXED_TYPES = frozenset({"smalltalk", "safety", "emergency_info", "emergency", "error", "content_withheld",
                         "language_not_supported", "instruction_refusal", "personal_probability_refusal",
                         "personal_interpretation_refusal", "personal_data_refusal", "scope_redirect"})


def limit_chat(resp: dict, view: ChatRelease) -> dict:
    """The final form of a MediBot answer in production. The bot that wrote it already held released entries only."""
    if resp["type"] == "emergency":
        return limit_emergency(resp, view)
    empty = {"fallback": True,
             "first_aid": not any(b.get("kind") == "list" or b.get("items") for b in resp["blocks"]),
             "tips": not any(b.get("items") for b in resp["blocks"]),
             "symptom_check": not any(b.get("kind") == "conditions" for b in resp["blocks"]),
             "symptom_prompt": not any(k.startswith("medibot-kb/condition/") for k in view.released)}
    if empty.get(resp["type"]):
        return withheld_response(view)
    refs = _refs(resp, view) if resp["type"] != "symptom_prompt" else {}
    if refs is None:
        log.error("a MediBot response of type %s could not be matched to released entries: withheld", resp["type"])
        return withheld_response(view)
    if resp["type"] == "smalltalk" and not view.entries:
        resp["blocks"] = [b for b in resp["blocks"] if b.get("kind") not in ("chips", "list")]
        resp["blocks"].append(rg._warn("Health information is switched off in this service until a clinician has "
                                       "reviewed it. " + rg.NOT_UNDERSTOOD_HELP, "caution"))
    elif resp["type"] == "symptom_check" and view.entries < view.total:
        resp["blocks"].append(rg._warn("Only conditions whose description has been reviewed by a clinician are "
                                       "compared here. Others are left out.", "info"))
    resp["text"] = rg.to_plain_text(resp)
    resp["content_release"] = _info(view, "released" if refs else "fixed_text")
    return _tag(resp, refs)


def limit_emergency(resp: dict, view: ChatRelease, first_aid: dict | None = None) -> dict:
    """Escalation and contacts always; instructions only where they are released.

    Kept: what was recognised, 112, Tele-MANAS, staying with the person. Left out unless reviewed and released: the
    first-aid steps of the knowledge base, the CPR steps, and MediBot's short instruction per category, which has no
    review record. The emergency operator gives instructions instead [CLINICAL].
    """
    em = resp.get("emergency") or {}
    cats, labels = list(em.get("categories") or []), list(em.get("labels") or [])
    if "cardiac_arrest" in cats and PATHWAY_REF in view.released:
        resp["pathway"] = {**(resp.get("pathway") or {}), "review_status": "approved"}
        resp["blocks"] = [b for b in resp["blocks"] if "pending clinical review" not in b.get("text", "")]
        resp["text"] = rg.to_plain_text(resp)
        return _tag(resp, {PATHWAY_REF: view.released[PATHWAY_REF]})
    out = {k: v for k, v in resp.items() if k not in ("blocks", "text", "pathway", "ref")}
    out["type"], blocks, refs = "emergency", [], {}
    if cats != ["crisis"]:
        blocks.append(rg._warn(f"What you describe may be a medical emergency. Call {EMERGENCY_NUMBER_INDIA} (India "
                               "emergency number) now or go to the nearest emergency department immediately. If you are "
                               "outside India, call your local emergency number.", "danger"))
        physical = [x for c, x in zip(cats, labels) if c != "crisis"]
        if physical:
            blocks.append(rg._list("What was recognised", physical))
        blocks.append(rg._para(OPERATOR_TEXT))
    if "crisis" in cats:
        label, advice, _patterns = RULES["crisis"]
        blocks.append(rg._list(label, [advice]))
        blocks.append(rg._para("You don't have to go through this alone. Talking to someone can help, and a trained "
                               "counsellor is available any time."))
    elif not cats:  # the general emergency text: the meaning was recognised, not one category
        blocks.append(rg._para("If this is about thoughts of ending your life, you can also call Tele-MANAS on 14416, "
                               "free, 24 hours a day. Please do not stay alone."))
        blocks.append(rg._para("If nothing is happening right now, ask your question again in general words."))
    if first_aid is not None:
        key = f"medibot-kb/first_aid/{first_aid['id']}"
        if view.released.get(key) == entry_checksum(first_aid):
            blocks.append({"kind": "list", "title": f"While waiting for help: {first_aid['title']}",
                           "items": first_aid["steps"], "ordered": True})
            blocks.append(rg._list("Important", first_aid["do_not"]))
            refs[key] = view.released[key]
    if cats != ["crisis"]:
        blocks.append(rg._para("Do not wait for symptoms to pass and do not rely on this service. If possible, ask "
                               "someone nearby to stay with you."))
    out["blocks"] = blocks
    out["text"] = rg.to_plain_text(out)
    out["content_release"] = {**_info(view, "escalation"), "instructions": "released" if refs else "withheld"}
    return _tag(out, refs)


def limit_decision(decision, question: str, view: ChatRelease):
    """The shared emergency and refusal decision, with unreleased text taken out. What was decided never changes."""
    resp = decision.response
    if decision.status == "emergency":
        cats = (resp.get("emergency") or {}).get("categories") or []
        decision.response = limit_emergency(resp, view, view.safety.first_aid(question, cats))
    elif decision.status == "refused" and resp is not None:
        if resp.get("type") == "safety":  # a refusal can quote an entry: write them from released ones only
            again = view.safety.refusal(view.safety.nlp.normalize(question))
            generic = {"About medicine doses": lambda: rg.dosage_refusal(None),
                       "About choosing a medicine": lambda: rg.prescribe_refusal([]),
                       "I can't diagnose": lambda: rg.diagnosis_refusal(None)}.get(resp["title"])
            if again is not None and again["title"] == resp["title"]:
                resp = again
            elif generic is not None:
                resp = generic()
        refs = _refs(resp, view)
        decision.response = withheld_response(view) if refs is None else _tag(resp, refs)
    return decision


def content_section(view: ChatRelease, section: str, items: list[dict]) -> dict:
    """The body of /api/content/<section> in production: released entries, and why others are missing."""
    return {"items": items, "content_release": _info(view, "released" if items else "withheld"),
            "notice": None if items else WITHHELD_TEXT.split(". ")[0] + ". Nothing in this section has been reviewed "
            "and released.", "emergency": {"number": EMERGENCY_NUMBER_INDIA, "text": rg.NOT_UNDERSTOOD_HELP}}


# ------------------------------------------------------------------------------------------------ saved answers
def _current(refs, released: dict[str, str]) -> bool:
    return isinstance(refs, dict) and all(released.get(k) == v for k, v in refs.items())


def stored_message(m: dict, view: ChatRelease | None) -> dict:
    """A saved MediBot message as it may be shown now. The stored copy is not changed.

    A reply is shown again only if it records which entries it used and each is still released with the same wording.
    Replies from before this rule, or from another environment, carry no such record and are withheld.
    """
    if view is None or m["role"] != "bot" or _current(m.get("refs"), view.released):
        return m
    resp = withheld_response(view, STORED_TEXT)
    old = m.get("response") or {}
    if old.get("type") == "emergency" or old.get("emergency"):
        resp = limit_emergency(old, view)
    return {**m, "text": resp["text"], "response": resp}


def _citations_current(s: Session, cfg: dict, citations: list[dict]) -> bool:
    from .models import MEDIBOT_PREFIX, KnowledgeDocument
    if capability_problem(s, cfg, ANSWERS):
        return False
    for c in citations:
        if str(c.get("doc_key")).startswith(MEDIBOT_PREFIX):
            return False                    # F11: saved before VITA and MediBot were parted
        doc = s.scalar(select(KnowledgeDocument).where(KnowledgeDocument.doc_key == str(c.get("doc_key")),
                                                       KnowledgeDocument.version == c.get("version")))
        if approval_problem(doc, cfg):
            return False
    return True


def stored_vita_messages(s: Session, cfg: dict, holder, messages: list[dict]) -> list[dict]:
    """Saved VITA messages as they may be shown now (saved copies stay as they are)."""
    if not enforced(cfg):
        return messages
    view = chat_release(s, cfg, holder)
    out = []
    for m in messages:
        r = m.get("response")
        if m["role"] != "assistant" or not isinstance(r, dict):
            out.append(m)
            continue
        r, why = dict(r), None
        blocks, citations = r.get("blocks") or [], r.get("citations") or []
        medical = bool(citations) or any(
            b.get("type") == "generated_answer" or (b.get("type") == "answer" and b.get("status") == "answered")
            for b in blocks)
        try:
            if medical and not (citations and _citations_current(s, cfg, citations)):
                why = "content_not_released"
            elif r.get("personal_context_used") and capability_problem(s, cfg, PERSONAL):
                why = "personal_release_gate"
        except Exception as exc:  # noqa: BLE001
            log.error("a saved answer could not be checked (%s): withheld", type(exc).__name__)
            why = "release_status_unavailable"
        shown = r.get("response")
        if isinstance(shown, dict) and not _current(shown.get("content_refs"), view.released):
            r["response"] = limit_emergency(shown, view) if r.get("mode") == "emergency" else \
                withheld_response(view, STORED_TEXT)
        if why:
            r.update(status="content_withheld", citations=[], records_used=[], tools_used=[],
                     content_release={"policy": "reviewed_content_only", "status": "withheld", "reason": why},
                     blocks=[{"type": "notice", "tone": "warning", "text": f"{STORED_TEXT} {rg.NOT_UNDERSTOOD_HELP}"}])
            for k in ("correction", "related_sources", "notice"):
                r.pop(k, None)
        out.append({**m, "response": r})
    return out
