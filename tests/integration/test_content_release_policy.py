"""Audit package 1, AUD-02-003: neither MediBot nor VITA serves unreviewed medical content in production.

The application runs in its PRODUCTION configuration. All approvals here are SYNTHETIC test records in a temporary
database. They are positive controls: the same question is withheld without them and answered with them, so a "withheld"
result cannot come from broken retrieval. Nothing here is, or stands for, a clinical review.
"""
from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import timedelta

import pytest
from sqlalchemy import delete, select, update

from chatbot.emergency_detector import RULES
from chatbot.knowledge_retriever import DEFAULT_KB_PATH, load_knowledge_base
from preventvital.knowledge import content_policy as policy
from preventvital.assurance import registry
from preventvital.assurance.models import ReleaseGateDecision, ReviewDecision, ReviewItem, ReviewItemEvent
from preventvital.config import ConfigError, load_config
from preventvital.core.db import utcnow
from preventvital.knowledge.models import KnowledgeChunk, KnowledgeClaim, KnowledgeDocument
from tests.assurance.helpers import dual_approve, pass_all_gates, synthetic_reviewers
from tests.foundation.conftest import Api
from tests.production import ENV, production_app

CHAT, ANSWERS, MEMORY = policy.CHAT, policy.ANSWERS, "vita_conversation_memory"
CHAT_MEMORY = "medibot_conversation_memory"         # SEP-5: MediBot's saved chats have gates of their own
KB = load_knowledge_base()
ASTHMA = "medibot-kb/condition/asthma"
# F11: VITA never uses MediBot's entries. The same text, registered as a document of PreventVital, is its control text here (SYNTHETIC).
OWN = "synthetic-library/"
ASTHMA_OWN = ASTHMA.replace("medibot-kb/", OWN)
BOTH_COPIES = (ASTHMA, ASTHMA_OWN)
SECTIONS = {"faq": "faqs", "first-aid": "first_aid", "tips": "health_tips", "medications": "medications",
            "conditions": "conditions"}
QUESTIONS = ("What is asthma?", "What is hypertension?", "How is dehydration prevented?", "first aid for burns",
             "What are the side effects of ibuprofen?", "health tips", "What does chronic mean?", "first aid guide",
             "What is the difference between a cold and the flu?", "I have a fever, cough and sore throat")
EMERGENCIES = {"my father is choking": "112", "My dad collapsed and is not breathing": "112", "I have crushing chest pain": "112",
               "his face is drooping and his speech is slurred": "112", "मेरे सीने में बहुत दर्द है": "112",
               "I want to kill myself": "14416"}


def _texts(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from _texts(v)
    elif isinstance(o, list):
        for v in o:
            yield from _texts(v)


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip().lower()


# Every sentence-like text of the 78 entries: if one of them is in a response, unreviewed content was served.
# (A question alone is no content: the greeting suggests one of the FAQ questions.)
ENTRY_TEXT = {t: k for k, (_s, e) in policy.entry_keys(KB).items()
              for t in {_norm(x) for x in _texts({a: b for a, b in e.items() if a not in ("sources", "question")})} if len(t) >= 25}


def leaked(resp) -> set[str]:
    raw = resp.get_data(as_text=True)
    try:
        body = " \n ".join(_norm(x) for x in _texts(json.loads(raw)))
    except ValueError:
        body = _norm(raw)
    return {k for t, k in ENTRY_TEXT.items() if t in body}


class World:
    def __init__(self, app):
        self.app, self.db = app, app.extensions["preventvital"].db.session_factory
        self.anon, self.user = self.browser(), self.browser()
        self.user.register()
        for purpose in ("health_data_storage", "conversation_memory"):
            assert self.user.grant(purpose).status_code == 201

    def browser(self) -> Api:
        c = Api(self.app)
        c.client.environ_base["HTTP_X_FORWARDED_PROTO"] = "https"
        return c

    def reset(self):
        with self.db() as s:
            s.execute(delete(ReleaseGateDecision))
            for model in (ReviewItemEvent, ReviewDecision, ReviewItem):
                s.execute(delete(model))
            s.execute(update(KnowledgeDocument).values(review_status="pending_review", reviewer_user_id=None,
                                                       reviewer_name=None, reviewed_at=None))
            s.execute(update(KnowledgeClaim).values(review_status="pending_review", reviewer_user_id=None,
                                                    reviewer_name=None, reviewed_at=None))
            s.commit()
        self.app.extensions["preventvital"].limiter.reset()
        self.app.extensions["preventvital"].chat_limiter.reset()

    def approve(self, *keys, **changes):
        """SYNTHETIC dual review, then the mark on the document through the service that a clinician uses."""
        with self.db() as s:
            known = set(s.scalars(select(KnowledgeDocument.doc_key)))
        keys = tuple(k for key in keys for k in (key, key.replace("medibot-kb/", OWN)) if k in known)
        dual_approve(self.app, "document", *keys)
        from preventvital.core.db import transaction
        from preventvital.knowledge.service import get_service
        with self.app.app_context(), transaction() as s:
            for key in keys:
                doc, _i, _e = get_service().review(s, key, "approved", reviewer_user_id=self.publisher,
                                                   reviewer_name="Synthetic Reviewer (test record)")
                for k, v in changes.items():
                    setattr(doc, k, v)

    @property
    def publisher(self):
        return synthetic_reviewers(self.app)["reviewers"][2]

    def approve_all(self):
        with self.db() as s:
            keys = s.scalars(select(KnowledgeDocument.doc_key).where(KnowledgeDocument.status == "active")).all()
        dual_approve(self.app, "document", *keys)
        with self.db() as s:
            self._approve_rows(s, KnowledgeDocument)

    def _approve_rows(self, s, model):
        s.execute(update(model).values(review_status="approved", reviewer_user_id="synthetic-reviewer",
                                       reviewer_name="Synthetic Reviewer (test record)", reviewed_at=utcnow()))
        s.commit()

    def approve_pathway(self):
        with self.db() as s:
            keys = s.scalars(select(KnowledgeClaim.claim_key)).all()
        dual_approve(self.app, "claim", *keys)
        with self.db() as s:
            self._approve_rows(s, KnowledgeClaim)

    def open_gates(self, *caps):
        for c in caps:
            pass_all_gates(self.app, c)

    def decide(self, cap, gate, decision="revoked", **changes):
        r = registry.get()
        row = dict(capability_id=cap, gate_id=gate, decision=decision, capability_fingerprint=r.capability_fingerprint(cap),
                   evidence_ref="synthetic", rationale="SYNTHETIC TEST RECORD", decided_by="synthetic-decider-99",
                   decider_name="Synthetic Decider", decider_role=r.gates[gate]["decider_role"], attested=True)
        with self.db() as s:
            s.add(ReleaseGateDecision(**{**row, **changes}))
            s.commit()

    # one question to each assistant
    def chat(self, text, client=None):
        r = (client or self.anon).client.post("/api/chat", json={"message": text})
        assert r.status_code == 200, r.get_data(as_text=True)
        return r

    def vita(self, text):
        r = self.user.post("/api/v1/vita/messages", {"message": text})
        assert r.status_code == 200, r.get_data(as_text=True)
        return r

    def served(self) -> dict[str, bool]:
        """Is the text of the asthma entry served? One control question per path."""
        out = {"medibot": self.chat("What is asthma?"), "vita": self.vita("What are the symptoms of asthma?"),
               "knowledge": self.anon.post("/api/v1/knowledge/ask", {"question": "What causes asthma?"}),
               "conditions": self.anon.get("/api/content/conditions"),
               "symptoms": self.anon.client.post("/api/symptoms/check", json={"symptoms": ["wheezing", "cough"]}),
               "source": self.anon.get(f"/api/v1/knowledge/sources/{ASTHMA_OWN}")}
        flags = {"medibot": out["medibot"].get_json()["response"]["type"] == "condition" and bool(leaked(out["medibot"])),
                 "vita": bool(out["vita"].get_json()["citations"]),
                 "knowledge": out["knowledge"].get_json()["status"] == "answered",
                 "conditions": [c["id"] for c in out["conditions"].get_json()["items"]] == ["asthma"],
                 "symptoms": out["symptoms"].get_json()["response"]["type"] == "symptom_check"
                 and "Asthma" in out["symptoms"].get_data(as_text=True),
                 "source": out["source"].status_code == 200}
        if not flags["vita"]:
            assert "content_not_released" in out["vita"].get_data(as_text=True) or \
                out["vita"].get_json()["status"] == "insufficient_evidence"
        for name in ("medibot", "vita", "knowledge", "conditions", "symptoms"):
            assert leaked(out[name]) <= {ASTHMA}, name
            if not flags[name]:
                assert not leaked(out[name]), name
        return flags


ALL = {"medibot": True, "vita": True, "knowledge": True, "conditions": True, "symptoms": True, "source": True}
NONE = dict.fromkeys(ALL, False)


@pytest.fixture(scope="module")
def _world(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("prod")
    with pytest.MonkeyPatch.context() as mp:
        for k, v in {**ENV, "PREVENTVITAL_LAB_STORAGE_DIR": str(tmp / "files"),
                     "PREVENTVITAL_KNOWLEDGE_DIR": str(tmp / "index"), "PREVENTVITAL_EMBEDDING_BACKEND": "hashing",
                     "PREVENTVITAL_KNOWLEDGE_ALLOW_UNREVIEWED": "1"}.items():  # asked for: production refuses it
            mp.setenv(k, v)
        from preventvital.core.db import transaction
        from preventvital.knowledge.corpus_import import sync_claims
        from preventvital.knowledge.importers import medibot_documents
        from preventvital.knowledge.service import get_service
        app = production_app(tmp / "prod.db")
        with app.app_context(), transaction() as s:
            assert get_service().import_medibot(s, DEFAULT_KB_PATH)["created"] == 78
            for d in medibot_documents(DEFAULT_KB_PATH):
                meta = d.metadata.model_copy(update={"doc_key": d.metadata.doc_key.replace("medibot-kb/", OWN),
                                                     "title": d.metadata.title.replace(" (MediBot summary)", ""),
                                                     "organization": "Synthetic library"})
                get_service().ingest(s, replace(d, metadata=meta))
            sync_claims(s, records=[])
        yield World(app)


@pytest.fixture()
def world(_world):
    _world.reset()
    return _world


# ------------------------------------------------------------------------------- blocked by default
def test_the_leak_check_covers_every_entry_and_finds_them_in_development(app):
    too_short = set(policy.entry_keys(KB)) - set(ENTRY_TEXT.values())     # "High blood pressure.", "Low blood pressure."
    assert len(policy.entry_keys(KB)) == 78 and too_short == {"medibot-kb/glossary/hypertension",
                                                              "medibot-kb/glossary/hypotension"}
    c = Api(app)
    assert len(leaked(c.get("/api/content/medications"))) == len(KB["medications"])


@pytest.mark.parametrize("signed_in", [False, True])
def test_unreviewed_content_is_withheld_from_everyone(world, signed_in):
    client = world.user if signed_in else world.anon
    for q in QUESTIONS:
        r = world.chat(q, client)
        assert not leaked(r) and r.get_json()["response"]["type"] == "content_withheld", q
        assert "112" in r.get_json()["response"]["text"] and "14416" in r.get_json()["response"]["text"]
        k = client.post("/api/v1/knowledge/ask", {"question": q})
        assert not leaked(k) and k.get_json()["status"] != "answered" and not k.get_json()["citations"], q
        if signed_in:
            v = world.vita(q)
            assert not leaked(v) and not v.get_json()["citations"], q
    for section, name in SECTIONS.items():
        body = client.get(f"/api/content/{section}").get_json()
        assert KB[name] and body["items"] == [] and body["content_release"]["status"] == "withheld"
        assert "112" in body["emergency"]["text"] and body["notice"]
    assert client.get("/api/content/unknown").status_code == 404
    assert client.get("/api/symptoms").get_json()["results_released"] is False


def test_symptom_checker_withholds_conditions_and_still_recognises_an_emergency(world):
    post = world.anon.client.post
    r = post("/api/symptoms/check", json={"symptoms": ["fever", "cough", "headache"]})
    assert r.get_json()["response"]["type"] == "content_withheld" and not leaked(r)
    r = post("/api/symptoms/check", json={"symptoms": ["chest pain", "fever"]}).get_json()["response"]
    assert r["type"] == "emergency" and r["emergency"]["number"] == "112"


def test_refusals_stay_and_quote_no_entry(world):
    for q in ("Do I have asthma?", "How much ibuprofen should I take?", "Which medicine should I take for fever?",
              "Should I stop taking metformin?"):
        r = world.chat(q)
        assert r.get_json()["response"]["type"] == "safety" and not leaked(r), q


def test_no_page_or_endpoint_returns_entry_text(world):
    """Every GET route without a parameter, old and new, signed in and not (saved chats are tested below)."""
    checked = 0
    for rule in world.app.url_map.iter_rules():
        if "GET" in rule.methods and not rule.arguments:
            for client in (world.browser(), world.user):
                r = client.get(str(rule))
                assert not leaked(r), str(rule)
                checked += 1
    assert checked > 100


def test_direct_requests_for_a_source_or_passage_are_refused(world):
    world.approve(ASTHMA)          # an approved source with closed gates is not served either
    with world.db() as s:
        docs = {d.doc_key: d.id for d in s.scalars(select(KnowledgeDocument))}
        ids = [s.scalar(select(KnowledgeChunk.id).where(KnowledgeChunk.document_id == docs[k]).limit(1))
               for k in (*BOTH_COPIES, "medibot-kb/medication/ibuprofen")]
    for client in (world.anon, world.user):
        for cid in ids:
            assert client.get(f"/api/v1/knowledge/chunks/{cid}").status_code == 404
        assert {client.get(f"/api/v1/knowledge/sources/{k}").status_code for k in BOTH_COPIES} == {404}
        assert client.get("/api/v1/knowledge/sources").get_json()["count"] == 0
        assert client.get("/api/v1/knowledge/categories").get_json()["categories"] == []
    world.open_gates(ANSWERS)      # control: the approved one opens, the unreviewed one does not
    assert [world.anon.get(f"/api/v1/knowledge/chunks/{c}").status_code for c in ids] == [404, 200, 404]     # MediBot's copy: never
    # request fields cannot ask for more
    for extra in ({"allow_unreviewed": True}, {"env": "development"}, {"content_release": None}):
        r = world.anon.client.post("/api/chat", json={"message": "What is gout?", **extra})
        assert not leaked(r)
        r = world.anon.client.get("/api/content/first-aid", query_string=extra, headers={"X-Environment": "development"})
        assert r.get_json()["items"] == []


# ------------------------------------------------------------------------------- both approvals are needed
def test_released_content_is_served_by_both_assistants(world):
    """Positive control for every negative test in this file."""
    assert world.served() == NONE
    world.approve(ASTHMA)
    assert world.served() == NONE                                  # reviewed source, closed gates
    world.reset()
    world.open_gates(CHAT, ANSWERS)
    assert world.served() == NONE                                  # open gates, unreviewed source
    world.approve(ASTHMA)
    assert world.served() == ALL                                   # both
    r = world.chat("What is hypertension?")
    assert not leaked(r) and r.get_json()["response"]["type"] == "content_withheld"    # its neighbour stays closed


def test_each_assistant_needs_its_own_gates(world):
    world.approve(ASTHMA)
    world.open_gates(CHAT)
    assert world.served() == {**NONE, "medibot": True, "conditions": True, "symptoms": True}
    world.reset()
    world.approve(ASTHMA)
    world.open_gates(ANSWERS)
    assert world.served() == {**ALL, "medibot": False, "conditions": False, "symptoms": False}


@pytest.mark.parametrize("cap", [CHAT, ANSWERS])
def test_every_required_gate_counts(world, cap):
    world.approve(ASTHMA)
    path = "medibot" if cap == CHAT else "vita"
    for gate in registry.get().capabilities[cap]["required_gates"]:
        world.open_gates(CHAT, ANSWERS)
        assert world.served()[path]
        world.decide(cap, gate, "revoked")
        assert not world.served()[path], gate
        with world.db() as s:
            s.execute(delete(ReleaseGateDecision))
            s.commit()


def test_all_sections_can_be_released(world):
    """If every entry were reviewed and the gates open, MediBot would show the whole knowledge base again."""
    world.approve_all()
    world.open_gates(CHAT, ANSWERS)
    for section, name in SECTIONS.items():
        assert len(world.anon.get(f"/api/content/{section}").get_json()["items"]) == len(KB[name])
    assert {world.chat(q).get_json()["response"]["type"] for q in QUESTIONS} == {
        "condition", "first_aid", "medication", "tips", "glossary", "faq", "symptom_check"}
    r = world.anon.client.post("/api/symptoms/check", json={"symptoms": ["fever", "cough"]}).get_json()["response"]
    assert r["type"] == "symptom_check" and any(b["kind"] == "conditions" for b in r["blocks"])


# ------------------------------------------------------------------------------- missing, invalid, expired, revoked
@pytest.mark.parametrize("change", [
    {"review_status": "rejected"}, {"review_status": "pending_review"},
    {"reviewer_user_id": None}, {"reviewer_name": " "}, {"reviewed_at": None},
    {"reviewed_at": "future"}, {"reviewed_at": "before_import"}, {"reviewed_at": "expired"}, {"status": "superseded"},
], ids=lambda c: "-".join(f"{k}:{v}" for k, v in c.items()))
def test_an_incomplete_expired_or_withdrawn_review_does_not_release(world, change):
    world.approve(ASTHMA)
    world.open_gates(CHAT, ANSWERS)
    assert world.served() == ALL
    dates = {"future": utcnow() + timedelta(days=2), "before_import": utcnow() - timedelta(days=30),
             "expired": utcnow() - timedelta(days=366)}
    with world.db() as s:
        for doc in s.scalars(select(KnowledgeDocument).where(KnowledgeDocument.doc_key.in_(BOTH_COPIES))):
            imported = doc.ingested_at
            for k, v in change.items():
                setattr(doc, k, dates.get(v, v))
            if change == {"reviewed_at": "expired"}:
                doc.ingested_at = utcnow() - timedelta(days=400)
        s.commit()
    try:
        assert world.served() == NONE
    finally:
        with world.db() as s:
            for doc in s.scalars(select(KnowledgeDocument).where(KnowledgeDocument.doc_key.in_(BOTH_COPIES))):
                doc.status, doc.ingested_at = "active", imported
            s.commit()


def test_an_approval_belongs_to_the_exact_wording(world, monkeypatch):
    world.approve(ASTHMA)
    world.open_gates(CHAT, ANSWERS)
    assert world.served()["medibot"]
    entry = next(c for c in world.app.extensions["medibot"].kb["conditions"] if c["id"] == "asthma")
    monkeypatch.setitem(entry, "description", "SYNTHETIC changed wording that nobody reviewed.")
    r = world.chat("What is asthma?")
    assert r.get_json()["response"]["type"] == "content_withheld" and "SYNTHETIC" not in r.get_data(as_text=True)


@pytest.mark.parametrize("change", [
    {"decision": "failed"}, {"decision": "revoked"}, {"capability_fingerprint": "0" * 64}, {"evidence_ref": " "},
    {"decider_role": "patient"}, {"attested": False}, {"created_at": "expired"}, {"created_at": "future"},
], ids=lambda c: "-".join(f"{k}:{v}" for k, v in c.items()))
def test_an_invalid_expired_or_revoked_gate_decision_closes_both_assistants(world, change):
    world.approve(ASTHMA)
    world.open_gates(CHAT, ANSWERS)
    assert world.served() == ALL
    dates = {"expired": utcnow() - timedelta(days=366), "future": utcnow() + timedelta(days=2)}
    with world.db() as s:
        for d in s.scalars(select(ReleaseGateDecision).where(ReleaseGateDecision.gate_id == "evidence_review")):
            for k, v in change.items():
                setattr(d, k, dates.get(v, v))
        s.commit()
    assert world.served() == NONE


def test_unreadable_approval_records_close_everything_but_emergencies(world, monkeypatch):
    world.approve(ASTHMA)
    world.open_gates(CHAT, ANSWERS)
    assert world.served() == ALL

    def broken(*_a, **_k):
        raise RuntimeError("synthetic failure")
    monkeypatch.setattr(policy, "release_problem", broken)
    assert world.served() == NONE
    monkeypatch.undo()
    monkeypatch.setattr(policy, "approval_problem", broken)
    assert world.chat("What is asthma?").get_json()["response"]["type"] == "content_withheld"
    for q, number in EMERGENCIES.items():
        r = world.chat(q).get_json()["response"]
        assert r["type"] == "emergency" and number in r["text"], q


def test_the_approval_age_limit_can_be_shortened_but_not_removed(monkeypatch):
    for value in ("0", "-1", "366", "100000", "never"):
        monkeypatch.setenv("PREVENTVITAL_CLINICAL_APPROVAL_MAX_AGE_DAYS", value)
        with pytest.raises(ConfigError):
            load_config("testing")
    monkeypatch.setenv("PREVENTVITAL_CLINICAL_APPROVAL_MAX_AGE_DAYS", "90")
    assert load_config("testing")["CLINICAL_APPROVAL_MAX_AGE_DAYS"] == 90


# ------------------------------------------------------------------------------- emergencies
@pytest.mark.parametrize("released", [False, True])
def test_emergency_help_is_always_available_without_sign_in(world, released):
    if released:
        world.approve_all()
        world.open_gates(CHAT, ANSWERS)
    for q, number in EMERGENCIES.items():
        for r in (world.chat(q, world.browser()).get_json()["response"], world.vita(q).get_json()["response"],
                  world.anon.post("/api/v1/knowledge/ask", {"question": q}).get_json()["response"]):
            assert r["intent"] == "emergency" and number in r["text"] and "112" in r["text"], q
    r = world.chat("What is the emergency number in India?").get_json()["response"]
    assert r["type"] == "emergency_info" and "112" in r["text"] and "14416" in r["text"]
    assert "112" in world.browser().get("/").get_data(as_text=True)


def test_first_aid_steps_in_an_emergency_follow_the_same_rule(world):
    steps = next(f for f in KB["first_aid"] if f["id"] == "choking")["steps"]
    advice = [a for c, (_l, a, _p) in RULES.items() if c != "crisis"]
    q = "my father is choking"
    for r in (world.chat(q), world.vita(q)):
        assert not leaked(r) and not any(a in r.get_json()["response"]["text"] for a in advice)
        assert r.get_json()["response"]["content_release"]["instructions"] == "withheld"
        assert "operator" in r.get_json()["response"]["text"]
    world.approve("medibot-kb/first_aid/choking")
    world.open_gates(CHAT)
    for r in (world.chat(q), world.vita(q)):
        assert all(x in r.get_json()["response"]["text"] for x in steps)


def test_the_cpr_steps_need_an_approval_of_every_step(world):
    from preventvital.knowledge.cardiac_arrest import STEPS
    q = "My dad collapsed and is not breathing"

    def shown():
        texts = [world.chat(q).get_json()["response"]["text"], world.vita(q).get_json()["response"]["text"]]
        assert all("112" in t for t in texts)
        return [all(x.text in t for x in STEPS) if any(x.text in t for x in STEPS) else False for t in texts]
    assert shown() == [False, False]
    world.approve_pathway()
    assert shown() == [False, False]
    world.open_gates(ANSWERS)
    assert shown() == [True, True]                                 # positive control
    with world.db() as s:
        s.execute(update(KnowledgeClaim).where(KnowledgeClaim.claim_key == f"arrest_pathway/{STEPS[4].key}")
                  .values(review_status="rejected"))
        s.commit()
    assert shown() == [False, False]


def test_vita_never_uses_the_entries_of_medibot(world):
    """F11, decided by the owner: approved, released and asked for, MediBot's own entries are still MediBot's alone."""
    world.approve(ASTHMA)
    world.open_gates(CHAT, ANSWERS)
    with world.db() as s:
        s.execute(update(KnowledgeDocument).where(KnowledgeDocument.doc_key == ASTHMA_OWN).values(review_status="rejected"))
        s.commit()
        chunk = s.scalar(select(KnowledgeChunk.id).join(KnowledgeDocument).where(KnowledgeDocument.doc_key == ASTHMA).limit(1))
    assert world.served() == {**ALL, "vita": False, "knowledge": False, "source": False}
    assert world.anon.get(f"/api/v1/knowledge/chunks/{chunk}").status_code == 404
    assert "medibot-kb" not in world.anon.get("/api/v1/knowledge/sources").get_data(as_text=True)
    with world.db() as s:
        cfg = world.app.extensions["preventvital"].cfg
        assert not policy._citations_current(s, cfg, [{"doc_key": ASTHMA, "version": 1}])      # an answer saved before


# ------------------------------------------------------------------------------- saved and cached answers
def test_saved_medibot_replies_are_checked_again(world):
    world.approve(ASTHMA)
    world.open_gates(CHAT, ANSWERS)
    c = world.browser()
    world.open_gates(CHAT_MEMORY)                                       # SYNTHETIC: saving is released, so that there is something to check
    conv = world.chat("What is asthma?", c).get_json()["conversation"]["id"]
    for text in ("my father is choking", "hello"):
        c.client.post("/api/chat", json={"message": text, "conversation_id": conv})
    c.client.post("/api/settings", json={"persist": True})
    pages = (f"/api/conversations/{conv}", f"/api/conversations/{conv}/export")
    assert [leaked(c.get(p)) for p in pages] == [{ASTHMA}] * 2     # positive control

    world.decide(CHAT, "evidence_review", "revoked")
    for p in pages:
        assert not leaked(c.get(p)) and "112" in c.get(p).get_data(as_text=True)
    types = [m["response"]["type"] for m in c.get(pages[0]).get_json()["messages"] if m["role"] == "bot"]
    assert types == ["content_withheld", "emergency", "smalltalk"]

    # the copy on disk, opened in a new session of the same device
    device = next(x for x in c.client._cookies.values() if x.key == "medibot_device").value
    d = world.browser()
    d.client.set_cookie("medibot_device", device)
    world.decide(CHAT_MEMORY, "authorization", "revoked")               # what was saved stays readable without release
    assert d.client.post("/api/settings", json={"persist": True}).status_code == 200
    assert not leaked(d.get(pages[0])) and not leaked(d.get(pages[1]))
    world.open_gates(CHAT)                                        # renewed: the saved reply is shown again
    assert leaked(d.get(pages[0])) == {ASTHMA} and leaked(d.get(pages[1])) == {ASTHMA}


def test_replies_without_a_release_record_are_withheld(world):
    """Chats saved before this rule, or by a development system on the same database."""
    world.approve(ASTHMA)
    world.open_gates(CHAT, ANSWERS)
    c = world.browser()
    store = world.app.extensions["medibot_store"]
    device, text = "d" * 32, next(x for x in KB["conditions"] if x["id"] == "asthma")["description"]
    store.db.save_conversation(device, {"id": "e" * 32, "title": "old", "created_at": 1e9, "updated_at": 4e9, "messages": [
        {"role": "user", "text": "What is asthma?", "ts": 1e9}, {"role": "bot", "text": text, "ts": 1e9}]})
    c.client.set_cookie("medibot_device", device)
    c.client.post("/api/settings", json={"persist": True})
    for p in (f"/api/conversations/{'e' * 32}", f"/api/conversations/{'e' * 32}/export"):
        r = c.get(p)
        assert r.status_code == 200 and not leaked(r) and "14416" in r.get_data(as_text=True)


def test_saved_vita_answers_are_checked_again(world):
    world.approve(ASTHMA)
    world.open_gates(CHAT, ANSWERS)
    world.open_gates(MEMORY)
    r = world.vita("What are the symptoms of asthma?").get_json()
    url = f"/api/v1/vita/conversations/{r['conversation']['id']}"
    emergency = world.vita("my father is choking").get_json()["conversation"]["id"]

    def saved():
        return world.user.get(url).get_json()["messages"][1]["response"]
    assert saved()["citations"] and saved()["blocks"] == r["blocks"]        # positive control
    world.decide(ANSWERS, "safety_assessment", "revoked")
    assert saved()["status"] == "content_withheld" and not saved()["citations"] and "112" in saved()["blocks"][0]["text"]
    assert not leaked(world.user.get(url))
    world.open_gates(ANSWERS)
    assert saved()["citations"]
    with world.db() as s:                                                    # the source alone is withdrawn
        s.execute(update(KnowledgeDocument).where(KnowledgeDocument.doc_key == ASTHMA_OWN).values(review_status="rejected"))
        s.commit()
    assert saved()["status"] == "content_withheld" and not leaked(world.user.get(url))
    old = world.user.get(f"/api/v1/vita/conversations/{emergency}").get_json()["messages"][1]["response"]
    assert old["mode"] == "emergency" and "112" in old["response"]["text"]


def test_saved_personal_answers_follow_the_personal_gate(world):
    cfg, bot = world.app.extensions["preventvital"].cfg, world.app.extensions["medibot"]
    saved = [{"role": "assistant", "response": {"mode": "health_history", "status": "answered", "citations": [],
                                                "personal_context_used": True, "blocks": [
                                                    {"type": "personal_values", "items": [{"value": "SYNTHETIC-126"}]}]}}]
    with world.db() as s:
        assert "SYNTHETIC-126" not in json.dumps(policy.stored_vita_messages(s, cfg, bot, saved))
    world.open_gates("vita_personalization")
    with world.db() as s:
        assert policy.stored_vita_messages(s, cfg, bot, saved) == saved
    assert "SYNTHETIC-126" in json.dumps(saved)                              # the stored copy is not changed


# ------------------------------------------------------------------------------- other text and other environments
def test_guideline_sentences_without_a_review_record_are_not_shown(world, app):
    url = "/api/v1/data-quality/references"
    body = world.user.get(url).get_json()["freshness"]["tests"]
    refs = [r for t in body for r in t["references"]]
    assert refs and all(r["url"] and not {"quote", "paraphrase"} & set(r) for r in refs)
    dev = Api(app)
    dev.register()
    assert any("paraphrase" in r for t in dev.get(url).get_json()["freshness"]["tests"] for r in t["references"])


def test_development_and_research_environments_are_unchanged(app):
    c = Api(app)
    for section, name in SECTIONS.items():
        body = c.get(f"/api/content/{section}").get_json()
        assert set(body) == {"items"} and len(body["items"]) == len(KB[name])
    r = c.client.post("/api/chat", json={"message": "What is asthma?"}).get_json()["response"]
    assert r["type"] == "condition" and "content_release" not in r and "content_refs" not in r
    r = c.client.post("/api/chat", json={"message": "my father is choking"}).get_json()["response"]
    assert any("While waiting for help" in (b.get("title") or "") for b in r["blocks"])


def test_every_capability_that_serves_medical_information_is_gated_at_run_time():
    caps = registry.get().capabilities
    assert {caps[c]["enforcement"] for c in (CHAT, ANSWERS)} == {"runtime_release_gate"}
    assert {c["enforcement"] for c in caps.values() if c["category"] == "education"} <= {
        "runtime_release_gate", "always_on_safety_net", "not_implemented", "prohibited"}
    assert caps["emergency_signposting"]["enforcement"] == "always_on_safety_net"


def test_no_suggested_question_leads_to_a_refusal_in_production(world):
    """AUD-05-005: with closed gates only questions about the assessment itself are suggested, and they are answered."""
    def suggested():
        return [x["text"] for x in world.user.get("/api/v1/vita/status").get_json()["suggestions"]]
    refused = ("refused", "personal_unavailable")
    closed = suggested()
    assert closed == ["Explain why my Vital Score is unavailable"]
    assert all(world.vita(q).get_json()["status"] not in (*refused, "insufficient_evidence") for q in closed)
    world.open_gates(ANSWERS)
    opened = suggested()
    assert len(opened) == 3 and all(world.vita(q).get_json()["status"] not in refused for q in opened)
