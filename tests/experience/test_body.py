"""UX-06: every function sentence is a word-for-word quote from an eligible stored source, and no record is read."""
import json
from pathlib import Path

import pytest

from preventvital.experience import body
from preventvital.knowledge import eligibility, profiles
from preventvital.labs.catalogue import get_catalogue

from .conftest import E

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = {"heart", "brain", "lungs", "liver", "kidneys", "pancreas", "digestive", "endocrine", "musculoskeletal"}


def _corpus():
    out = {}
    for p in (ROOT / "knowledge" / "corpus").rglob("*.json"):
        d = json.loads(p.read_text())
        out[d["metadata"]["doc_key"]] = (p.name.split("--", 1)[0], " ".join(s["text"] for s in d["sections"]))
    return out


def test_all_required_systems_quote_the_corpus_exactly():
    corpus = _corpus()
    data = body.load()
    assert {x["id"] for x in data["systems"]} == REQUIRED
    excluded = eligibility.load_state().excluded
    for x in data["systems"]:
        assert x["function"], x["id"]
        for q in x["function"]:
            source_id, text = corpus[q["doc_key"]]
            assert " ".join(q["quote"].split()) in " ".join(text.split()), (x["id"], q)
            assert source_id not in excluded
            assert source_id == q["doc_key"].replace("/", "_").replace("-", "_")  # the runtime exclusion lookup


def test_references_exist():
    assets = {a["id"]: a for a in json.loads((ROOT / "frontend/src/illustrations/registry.json").read_text())["assets"]}
    for x in body.load()["systems"]:
        assert set(x["conditions"]) <= set(profiles.CONDITIONS)
        assert set(x["lab_tests"]) <= set(get_catalogue().tests)
        for i in x["illustrations"]:
            assert assets[i]["kind"] == "anatomical" and assets[i]["license"] and assets[i]["alt"]


def test_grouping_is_marked_as_not_clinically_reviewed():
    assert body.load()["review"]["status"] == "PENDING_REVIEW"


def test_api_is_public_and_never_invents_missing_evidence(api):
    r = api.get(f"{E}/body-systems").get_json()
    assert len(r["systems"]) == 9 and "not a picture of your body" in r["notice"]
    d = api.get(f"{E}/body-systems/liver").get_json()  # empty knowledge store in tests
    assert d["function"] == [] and d["function_status"] == "no_eligible_source"
    assert api.get(f"{E}/body-systems/spleen").status_code == 404


@pytest.fixture()
def dev(app, monkeypatch):
    """Development visibility: unreviewed sources may be shown, labelled."""
    monkeypatch.setitem(app.extensions["preventvital"].cfg, "KNOWLEDGE_ALLOW_UNREVIEWED", True)
    return app


def _store(app, quote, status="pending_review", key="medlineplus/test/liver-function-tests"):
    from preventvital.knowledge.models import KnowledgeChunk, KnowledgeDocument
    with app.extensions["preventvital"].db.session_factory() as s:
        d = KnowledgeDocument(doc_key=key, title="Liver Function Tests", organization="MedlinePlus", license="PD",
                              file_format="json", checksum="0" * 64, review_status=status)
        s.add(d)
        s.flush()
        s.add(KnowledgeChunk(id="c" * 32, document_id=d.id, seq=0, text=f"Before. {quote} After.", text_sha="0" * 64))
        s.commit()


QUOTE = 'Bile is a digestive "juice" that your liver makes.'


def test_a_quote_needs_a_visible_source_that_still_contains_it(dev, api):
    _store(dev, QUOTE)
    d = api.get(f"{E}/body-systems/liver").get_json()
    assert [q["quote"] for q in d["function"]] == [QUOTE]
    assert d["function"][0]["source"]["review_status"] == "pending_review"


@pytest.mark.parametrize("text,status", [("Bile is made elsewhere.", "pending_review"), (QUOTE, "rejected")])
def test_changed_or_rejected_source_shows_nothing(dev, api, text, status):
    _store(dev, text, status)
    assert api.get(f"{E}/body-systems/liver").get_json()["function"] == []


def test_production_visibility_hides_unreviewed_sources(app, api, monkeypatch):
    _store(app, QUOTE)
    monkeypatch.setitem(app.extensions["preventvital"].cfg, "KNOWLEDGE_ALLOW_UNREVIEWED", False)
    assert api.get(f"{E}/body-systems/liver").get_json()["function"] == []


def test_response_does_not_depend_on_the_patient(confirmed, new_api):
    client, _rid, _ids = confirmed
    assert client.get(f"{E}/body-systems/kidneys").get_json() == new_api().get(f"{E}/body-systems/kidneys").get_json()
