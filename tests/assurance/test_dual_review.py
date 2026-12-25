"""CG-01: a medical content is released in production only by two different, verified, independent reviewers.

Every person, qualification and decision here is SYNTHETIC and lives in a temporary database."""
from __future__ import annotations

from datetime import timedelta
from functools import partial
from threading import Barrier, Thread

import pytest
from sqlalchemy import select, update

from chatbot.knowledge_retriever import DEFAULT_KB_PATH
from preventvital.assurance import dual_review, service, workflow
from preventvital.assurance.models import (ReviewDecision, ReviewerCredential, ReviewItem, ReviewItemEvent)
from preventvital.core.db import transaction, utcnow
from preventvital.core.errors import ApiError
from preventvital.knowledge import content_policy as policy
from preventvital.knowledge.models import KnowledgeDocument
from preventvital.knowledge.service import get_service
from preventvital.models import User
from tests.assurance.conftest import ADMIN, api, app, make_app, new_api, staff  # noqa: F401
from tests.assurance.helpers import credential_body, decide, dual_approve, synthetic_reviewers
from tests.dataquality.test_postgres import pg_app  # noqa: F401

PROD = {"ENV_NAME": "production", "CLINICAL_APPROVAL_MAX_AGE_DAYS": 365}
DOC, OTHER = "medibot-kb/condition/asthma", "medibot-kb/condition/diabetes"


@pytest.fixture()
def world(app):  # noqa: F811
    return World(app)


class World:
    def __init__(self, app):  # noqa: F811
        self.app, self.db = app, app.extensions["preventvital"].db.session_factory
        with app.app_context(), transaction() as s:
            get_service().import_medibot(s, DEFAULT_KB_PATH)
        who = synthetic_reviewers(app)
        self.submitter, self.admin, (self.a, self.b, self.c) = who["submitter"], who["admin"], who["reviewers"]

    def open(self, key=DOC, by=None) -> str:
        with self.db() as s:
            item = dual_review.open_review(s, by or self.submitter, "document", key)
            s.commit()
            return item.id

    def decide(self, item_id, who, decision="approve", **kw):
        with self.db() as s:
            row = decide(s, s.get(ReviewItem, item_id), who, decision, **kw)
            s.commit()
            return row.kind, row.slot

    def refused(self, item_id, who, code, decision="approve", **kw):
        with pytest.raises(ApiError) as exc:
            self.decide(item_id, who, decision, **kw)
        assert exc.value.code == code

    def problem(self, key=DOC, cfg=None):
        with self.db() as s:
            doc = s.scalar(select(KnowledgeDocument).where(KnowledgeDocument.doc_key == key, KnowledgeDocument.status == "active"))
            return dual_review.problem(s, cfg or PROD, "document", key, doc.version, policy.document_digest(s, doc))

    def change(self, model, where, **values):
        with self.db() as s:
            s.execute(update(model).where(where).values(**values))
            s.commit()


# ------------------------------------------------------------------------------------------------ the normal way
def test_two_independent_reviewers_are_needed_and_enough(world):
    assert world.problem() == "dual_approval_missing"
    item = world.open()
    assert world.problem() == "dual_approval_incomplete"
    assert world.decide(item, world.a) == ("review", 1)
    assert world.problem() == "dual_approval_incomplete"            # one yes releases nothing
    assert world.decide(item, world.b) == ("review", 2)
    assert world.problem() is None
    assert world.problem(OTHER) == "dual_approval_missing"          # and it counts for this content only
    world.refused(item, world.c, "item_closed")
    with world.db() as s:
        names = [(r.reviewer_name, r.qualification) for r in service.decisions(s, item)]
        assert names == [("Synthetic Doctor 1", "SYNTHETIC qualification"), ("Synthetic Doctor 2", "SYNTHETIC qualification")]
        assert [e["event"] for e in dual_review.history(s, item)] == ["submitted", "decided", "decided", "closed"]


def test_the_document_is_marked_approved_in_production_only_after_the_dual_review(world, monkeypatch):
    svc = world.app.extensions["preventvital"]
    monkeypatch.setitem(svc.cfg, "ENV_NAME", "production")

    def mark(by):
        with world.app.app_context(), transaction() as s:
            get_service().cfg["ENV_NAME"] = "production"
            return get_service().review(s, DOC, "approved", reviewer_user_id=by, reviewer_name="Typed Name")[0].reviewer_name
    with pytest.raises(ApiError) as exc:
        mark(world.c)
    assert exc.value.code == "dual_approval_missing"
    dual_approve(world.app, "document", DOC)
    with pytest.raises(ApiError) as exc:
        mark("0" * 32)                                               # an account without a verified qualification
    assert exc.value.code == "credential_required"
    assert mark(world.c) == "Synthetic Doctor 3, SYNTHETIC qualification"      # never the typed name


# ------------------------------------------------------------------------------------------------ who may not decide
def test_nobody_reviews_their_own_content(world):
    with world.db() as s:                                            # a clinician who also wrote it
        s.execute(update(KnowledgeDocument).where(KnowledgeDocument.doc_key == DOC).values(ingested_by=world.a))
        s.commit()
    world.refused(world.open(), world.a, "self_review_forbidden")    # the author
    item = world.open(OTHER, by=world.b)
    world.refused(item, world.b, "self_review_forbidden")            # the person who submitted it


def test_the_same_reviewer_counts_once(world):
    item = world.open()
    world.decide(item, world.a)
    world.refused(item, world.a, "already_reviewed")
    assert world.problem() == "dual_approval_incomplete"


def test_one_person_with_two_accounts_counts_once(world):
    # The administrator cannot verify the same registration for a second account, however it is written.
    for n, changes in enumerate(({"registration_number": "syn 0001"}, {"registration_number": "SYN0001", "full_name": "Synthetic  doctor 1",
                                                                       "registration_body": "Another spelling of the council"})):
        with world.db() as s, pytest.raises(ApiError) as exc:
            workflow.verify_credential(s, world.admin, credential_body(world.b, 1, **changes))
        assert exc.value.code == "identity_already_registered", n
    # And if such a record exists all the same, the second decision is refused, and an old one does not count.
    item = world.open()
    world.decide(item, world.a)
    with world.db() as s:
        first = s.scalar(select(ReviewerCredential).where(ReviewerCredential.user_id == world.a))
        key, number, name = first.identity_key, first.number_key, first.full_name
    second = ReviewerCredential.user_id == world.b
    world.change(ReviewerCredential, second, identity_key=key)
    world.refused(item, world.b, "duplicate_reviewer")
    world.change(ReviewerCredential, second, identity_key="x" * 64, number_key=number, full_name=name.upper())
    world.refused(item, world.b, "duplicate_reviewer")
    world.change(ReviewerCredential, second, number_key="y" * 64, full_name="Synthetic Doctor 2")
    world.decide(item, world.b)
    assert world.problem() is None
    world.change(ReviewerCredential, second, number_key=number, full_name=name)
    assert world.problem() == "dual_approval_invalid"


@pytest.mark.parametrize("change", [
    {"status": "revoked"}, {"expires_on": "2020-01-01"}, {"expires_on": None}, {"scope": []}, {"scope": ["claim"]}, {"identity_key": None}])
def test_a_reviewer_needs_a_current_qualification_for_the_subject(world, change):
    item = world.open()
    world.change(ReviewerCredential, ReviewerCredential.user_id == world.a, **change)
    world.refused(item, world.a, "credential_required")


def test_accounts_without_the_role_or_that_are_disabled_cannot_review(world):
    item = world.open()
    world.refused(item, world.admin, "credential_required")          # an administrator is not a reviewer
    world.change(User, User.id == world.a, status="disabled")
    world.refused(item, world.a, "credential_required")


def test_reviewers_who_verified_each_other_are_not_independent(world):
    item = world.open()
    world.decide(item, world.a)
    world.change(ReviewerCredential, ReviewerCredential.user_id == world.b, verified_by=world.a)
    world.refused(item, world.b, "reviewers_not_independent")


def test_a_qualification_needs_every_field_and_another_administrator(world):
    for field in ("full_name", "registration_number", "registration_body", "verification_ref", "scope", "expires_on"):
        body = credential_body(world.a, 9)
        body.pop(field)
        with world.db() as s, pytest.raises(ApiError):
            workflow.verify_credential(s, world.admin, body)
    for changes in ({"scope": []}, {"expires_on": "2020-01-01"}, {"expires_on": "2099-01-01"}, {"registration_number": "none"}):
        with world.db() as s, pytest.raises(ApiError):
            workflow.verify_credential(s, world.admin, credential_body(world.a, 9, **changes))
    with world.db() as s, pytest.raises(ApiError) as exc:
        workflow.verify_credential(s, world.a, credential_body(world.a, 9))
    assert exc.value.code == "self_verification_forbidden"


# ------------------------------------------------------------------------------------------------ conflict of interest, dispute
def test_the_conflict_of_interest_declaration_is_required_and_a_conflict_never_counts(world):
    item = world.open()
    world.refused(item, world.a, "coi_declaration_required", coi_declared=None)
    world.refused(item, world.a, "invalid_field", coi_declared=True)              # says yes without saying what
    assert world.decide(item, world.a, coi_declared=True, coi_details="SYNTHETIC: works for the publisher") == ("review", None)
    world.decide(item, world.b)
    assert world.problem() == "dual_approval_incomplete"
    world.decide(item, world.c)
    assert world.problem() is None


@pytest.mark.parametrize("settled,expected", [("approve", None), ("reject", "dual_approval_rejected"),
                                              ("changes_requested", "dual_approval_rejected")])
def test_a_disagreement_is_settled_by_a_third_person(world, settled, expected):
    item = world.open()
    world.decide(item, world.a)
    world.decide(item, world.b, "reject")
    assert world.problem() == "dual_approval_disputed"
    world.refused(item, world.a, "already_reviewed", settled)        # none of the two can settle it
    world.refused(item, world.c, "invalid_field", settled, comments="")           # and never without a reason
    assert world.decide(item, world.c, settled) == ("adjudication", 3)
    assert world.problem() == expected


def test_two_rejections_are_a_rejection(world):
    item = world.open()
    world.decide(item, world.a, "reject")
    world.decide(item, world.b, "reject")
    assert world.problem() == "dual_approval_rejected"


def test_the_first_opinion_is_hidden_from_the_second_reviewer(world):
    item_id = world.open()
    world.decide(item_id, world.a, "reject", comments="SYNTHETIC first opinion")
    with world.db() as s:
        item, rows = s.get(ReviewItem, item_id), service.decisions(s, item_id)
        shown = service.item_json(item, rows, full=True, viewer=world.b)
        assert "first opinion" not in str(shown) and shown["decisions_hidden"] == 1
        assert "first opinion" in str(service.item_json(item, rows, full=True, viewer=world.a))


# ------------------------------------------------------------------------------------------------ content, time, withdrawal
def test_any_change_of_the_content_ends_the_approval(world):
    dual_approve(world.app, "document", DOC)
    assert world.problem() is None
    world.change(KnowledgeDocument, KnowledgeDocument.doc_key == DOC, title="Asthma, changed")
    assert world.problem() == "dual_approval_content_changed"
    dual_approve(world.app, "document", DOC)                         # a new review of the new content
    assert world.problem() is None


def test_a_change_between_two_reviews_stops_the_second(world):
    item = world.open()
    world.decide(item, world.a)
    world.change(KnowledgeDocument, KnowledgeDocument.doc_key == DOC, title="Asthma, changed")
    world.refused(item, world.b, "content_changed")
    world.refused(world.open(), world.b, "content_changed", content_checksum="0" * 64)     # reviewed something else
    with world.db() as s:                                            # opening the new review closed the old one
        assert s.get(ReviewItem, item).status == "closed"


def test_an_approval_ends_by_time_and_by_withdrawal(world):
    [item] = dual_approve(world.app, "document", DOC)
    assert world.problem(cfg={**PROD, "CLINICAL_APPROVAL_MAX_AGE_DAYS": 0}) == "dual_approval_expired"
    old = utcnow() - timedelta(days=400)
    world.change(ReviewItem, ReviewItem.id == item, created_at=old)
    with world.db() as s:                                            # only one of the two is too old
        s.execute(update(ReviewDecision).where(ReviewDecision.item_id == item, ReviewDecision.slot == 1).values(created_at=old))
        s.commit()
    assert world.problem() == "dual_approval_expired"
    dual_approve(world.app, "document", DOC)
    assert world.problem() is None
    with world.db() as s:
        newest = s.scalar(select(ReviewItem).order_by(ReviewItem.version.desc()).limit(1))
        dual_review.revoke(s, s.get(User, world.admin), newest.id, "SYNTHETIC")
        s.commit()
    assert world.problem() == "dual_approval_revoked"                # the older approval does not come back


def test_a_revoked_qualification_ends_the_approvals_made_with_it(world):
    dual_approve(world.app, "document", DOC)
    with world.db() as s:
        cred = s.scalar(select(ReviewerCredential).where(ReviewerCredential.user_id == world.a))
        workflow.revoke_credential(s, world.admin, cred.id, "SYNTHETIC")
        s.commit()
    assert world.problem() == "reviewer_qualification_revoked"


def test_an_approval_from_the_future_or_before_the_review_does_not_count(world):
    for moment in (utcnow() + timedelta(days=2), utcnow() - timedelta(days=2)):
        [item] = dual_approve(world.app, "document", DOC)
        world.change(ReviewDecision, ReviewDecision.item_id == item, created_at=moment)
        assert world.problem() == "dual_approval_invalid"


# ------------------------------------------------------------------------------------------------ old and altered records
def test_single_approvals_from_before_do_not_count(world):
    """An old record: no link to content, no place, no qualification. Not even two of them, and not if somebody links it."""
    with world.db() as s:
        old = ReviewItem(item_type="document", ref=DOC, version=1, title="old", content={}, content_checksum="c" * 64,
                         required_reviewers=2, status="closed", created_by=world.submitter)
        s.add(old)
        s.flush()
        for uid in (world.a, world.b):
            s.add(ReviewDecision(item_id=old.id, reviewer_user_id=uid, reviewer_name="Typed", qualification="Typed",
                                 decision="approve", coi_declared=False, content_checksum="c" * 64, kind="review"))
        s.commit()
        item = old.id
    assert world.problem() == "dual_approval_missing"
    with world.db() as s:
        doc = s.scalar(select(KnowledgeDocument).where(KnowledgeDocument.doc_key == DOC))
        linked = dict(subject_kind="document", subject_key=DOC, subject_version=doc.version, subject_digest=policy.document_digest(s, doc))
    world.change(ReviewItem, ReviewItem.id == item, **linked)
    assert world.problem() == "dual_approval_incomplete"
    for place, uid in enumerate((world.a, world.b), 1):
        world.change(ReviewDecision, ReviewDecision.reviewer_user_id == uid, slot=place)
    assert world.problem() == "dual_approval_invalid"                # still no verified qualification behind it


def test_decisions_and_events_cannot_be_changed_or_removed_by_the_application(world):
    [item] = dual_approve(world.app, "document", DOC)
    for model in (ReviewDecision, ReviewItemEvent):
        with world.db() as s:
            row = s.scalar(select(model).where(model.item_id == item))
            setattr(row, "comments" if model is ReviewDecision else "detail", "x" if model is ReviewDecision else {"x": 1})
            with pytest.raises(dual_review.RecordIsFinal):
                s.flush()
            s.rollback()
            s.delete(s.scalar(select(model).where(model.item_id == item)))
            with pytest.raises(dual_review.RecordIsFinal):
                s.flush()


def test_unreadable_or_unknown_records_mean_not_approved(world):
    assert dual_review.problem(None, PROD, "document", DOC, 1, "x") == "dual_approval_unreadable"
    with world.db() as s:
        assert dual_review.problem(s, PROD, "no-such-kind", DOC, 1, "x") == "dual_approval_unreadable"


# ------------------------------------------------------------------------------------------------ at the same moment
def _at_once(*jobs) -> list:
    gate, out = Barrier(len(jobs)), [None] * len(jobs)

    def run(i, job):
        gate.wait()
        try:
            out[i] = job()
        except ApiError as exc:
            out[i] = exc.code
        except Exception as exc:  # noqa: BLE001 - the test looks at it
            out[i] = type(exc).__name__
    threads = [Thread(target=run, args=(i, j)) for i, j in enumerate(jobs)]
    [t.start() for t in threads]
    [t.join(30) for t in threads]
    return out


def _race(w: World):
    for key in (DOC, OTHER, "medibot-kb/condition/hypertension"):
        # The same reviewer twice at once: one decision.
        item = w.open(key)
        res = _at_once(*[partial(w.decide, item, w.a)] * 4)
        assert sum(isinstance(r, tuple) for r in res) == 1, res
        assert w.problem(key) == "dual_approval_incomplete"
        # Two different reviewers at once for one free place: never more than two counted decisions.
        res = _at_once(partial(w.decide, item, w.b), partial(w.decide, item, w.c, "reject"))
        with w.db() as s:
            rows = service.decisions(s, item)
            slots = [r.slot for r in rows]
            assert len(slots) == len(set(slots)) and len([r for r in rows if r.kind == "review"]) <= 2, (res, slots)
        # The same content opened twice at once: one open review.
    res = _at_once(*[lambda: w.open("medibot-kb/condition/migraine")] * 4)
    with w.db() as s:
        open_ = s.scalars(select(ReviewItem).where(ReviewItem.subject_key == "medibot-kb/condition/migraine",
                                                   ReviewItem.status == "open")).all()
    assert len(open_) == 1, res


def test_decisions_at_the_same_moment(world):
    _race(world)


def test_decisions_at_the_same_moment_on_postgres(pg_app):  # noqa: F811
    _race(World(pg_app))


# ------------------------------------------------------------------------------------------------ over the API
def test_the_api_has_no_way_around(app, new_api):  # noqa: F811
    w = World(app)
    patient = new_api()
    patient.register()
    path = f"{ADMIN}/content-reviews"
    assert new_api().post(path, {"kind": "document", "key": DOC}).status_code == 401
    assert patient.post(path, {"kind": "document", "key": DOC}).status_code == 403
    admin = staff(app, new_api, "admin", "root@example.test")
    made = admin.post(path, {"kind": "document", "key": DOC})
    assert made.status_code == 201, made.get_json()
    item = made.get_json()["item"]
    body = {"decision": "approve", "comments": "x", "coi_declared": False, "content_checksum": item["content_checksum"]}
    assert admin.post(path, {"kind": "document", "key": DOC}).get_json()["code"] == "review_already_open"
    assert admin.post(path, {"kind": "document", "key": DOC, "content": {"text": "mine"}}).status_code == 400     # only stored content
    assert admin.post(path, {"kind": "nothing", "key": DOC}).status_code == 400
    assert admin.post(path, {"kind": "document", "key": "no/such"}).status_code == 404
    decide_at = f"{ADMIN}/review-items/{item['id']}/decisions"
    assert admin.post(decide_at, body).status_code == 403                                   # the administrator
    doctor = staff(app, new_api, "clinician", "unverified@example.test")
    r = doctor.post(decide_at, {**body, "reviewer_name": "Dr Typed", "qualification": "MD"})
    assert (r.status_code, r.get_json()["code"]) == (403, "credential_required")            # typed names prove nothing
    assert patient.post(decide_at, body).status_code == 403
    for extra in ({"force": True}, {"slot": 1}, {"reviewer_user_id": w.a}):
        assert doctor.post(decide_at, {**body, **extra}).status_code == 400
    status = admin.get(f"{path}?kind=document&key={DOC}").get_json()
    assert status["approved"] is False and status["problem"] == "dual_approval_incomplete"
    history = admin.get(f"{ADMIN}/review-items/{item['id']}/history").get_json()
    assert history["events"][0]["event"] == "submitted"
    assert admin.post(f"{ADMIN}/review-items/{item['id']}/revoke", {"reason": "SYNTHETIC"}).status_code == 200
    assert doctor.post(f"{ADMIN}/review-items/{item['id']}/revoke", {"reason": "SYNTHETIC"}).status_code == 403
