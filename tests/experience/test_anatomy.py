"""UX-05 (flat explorer): the anatomy register quotes stored sentences exactly and stays closed in production."""
import copy
import json
from pathlib import Path

import pytest
from PIL import Image

from preventvital.experience import anatomy, body
from preventvital.knowledge import eligibility

from .conftest import E
from .test_body import _corpus, _store, dev  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
HEART = "The mitral valve separates the left atrium and left ventricle."


def test_register_loads_and_every_quote_is_stored_word_for_word():
    corpus, excluded = _corpus(), eligibility.load_state().excluded
    data = anatomy.load()
    assert {d["system_id"] for d in data["systems"]} == {x["id"] for x in body.load()["systems"]}
    quotes = [p["sentence"] for d in data["systems"] for p in d["places"] if p["sentence"]]
    assert quotes
    for q in quotes:
        source_id, text = corpus[q["doc_key"]]
        assert " ".join(q["quote"].split()) in " ".join(text.split()), q
        assert source_id not in excluded and source_id == q["doc_key"].replace("/", "_").replace("-", "_")


def test_drawings_are_registered_licensed_and_nothing_is_reviewed():
    assets = {a["id"]: a for a in json.loads((ROOT / "frontend/src/illustrations/registry.json").read_text())["assets"]}
    for d in anatomy.load()["systems"]:
        a = assets[d["drawing"]]
        assert a["kind"] == "anatomical" and a["license"] and a["attribution"] and a["clinical_review_status"] == "not_reviewed"
        for p in d["places"]:
            assert p["review_state"] == "unreviewed" and p["reviewers"] == []


def test_markers_do_not_cover_each_other_on_a_320px_screen():
    """The drawing is at least 270 px wide there; the 24 px boxes of two markers must not overlap (tools/browser/ux05_check.js)."""
    for d in anatomy.load()["systems"]:
        w, h = Image.open(ROOT / "static/illustrations" / f"{d['drawing']}.webp").size
        at = [(p["x"] * 2.7, p["y"] * 2.7 * h / w, p["name"]) for p in d["places"]]
        for i, a in enumerate(at):
            for b in at[i + 1:]:
                assert max(abs(a[0] - b[0]), abs(a[1] - b[1])) >= 24, (d["system_id"], a[2], b[2])


@pytest.mark.parametrize("change", [
    lambda d, p: d.update(system_id="spleen"), lambda d, p: d.update(drawing="stroke"),
    lambda d, p: p.update(number=7), lambda d, p: p.update(x=101), lambda d, p: p.update(name=" "),
    lambda d, p: p.update(sentence={"quote": "x"}), lambda d, p: p.update(review_state="approved"),
    lambda d, p: p.update(review_state="ok"), lambda d, p: p.update(extra=1)])
def test_an_invalid_register_is_refused(change):
    data = copy.deepcopy(anatomy.load())
    change(data["systems"][0], data["systems"][0]["places"][0])
    with pytest.raises(ValueError, match="anatomy register"):
        anatomy.validate(data, body.load()["systems"])


def test_places_carry_only_eligible_sentences(dev, api):  # noqa: F811
    _store(dev, HEART, key="nhlbi/heart/blood-flow")
    a = api.get(f"{E}/body-systems/heart").get_json()["anatomy"]
    assert a["drawing"] == "heart" and [p["number"] for p in a["places"]] == list(range(1, len(a["places"]) + 1))
    by = {p["name"]: p for p in a["places"]}
    assert by["Mitral Valve"]["sentence"]["quote"] == HEART and by["Mitral Valve"]["sentence_status"] == "available"
    assert by["Aorta"]["sentence"] is None and by["Aorta"]["sentence_status"] == "no_eligible_source"
    brain = api.get(f"{E}/body-systems/brain").get_json()["anatomy"]
    assert {p["sentence_status"] for p in brain["places"]} == {"not_stored"}
    assert all(p["review_state"] == "unreviewed" for p in brain["places"])


def test_production_delivers_no_unreviewed_place(app, api, monkeypatch):
    _store(app, HEART, key="nhlbi/heart/blood-flow")
    monkeypatch.setitem(app.extensions["preventvital"].cfg, "ILLUSTRATION_POLICY", "off")  # forced by production config
    monkeypatch.setitem(app.extensions["preventvital"].cfg, "KNOWLEDGE_ALLOW_UNREVIEWED", False)
    for x in body.load()["systems"]:
        assert api.get(f"{E}/body-systems/{x['id']}").get_json()["anatomy"] is None, x["id"]


def test_places_do_not_depend_on_the_person(confirmed, new_api):
    client, _rid, _ids = confirmed
    assert client.get(f"{E}/body-systems/heart").get_json() == new_api().get(f"{E}/body-systems/heart").get_json()
