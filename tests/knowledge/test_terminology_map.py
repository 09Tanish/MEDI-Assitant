"""Phase 18: versioned terminology mapping stays unreviewed and inactive."""
import copy

from preventvital.knowledge import multilingual, terminology_map as tm


def test_v1_mapping_validates_and_nothing_is_active():
    data = tm.load()
    assert data["version"] == "1.0.0" and len(data["terms"]) >= 50
    for t in data["terms"]:
        for tr in t["translations"].values():
            assert tr["status"] == "unreviewed" and tr["active"] is False
    assert tm.active_translations(data, "hi") == {} and tm.active_translations(data, "te") == {}


def test_emergency_terms_flagged_and_queued_with_two_reviewers():
    data = tm.load()
    emergency = {t["id"] for t in data["terms"] if t["emergency_term"]}
    assert {"heart_attack", "cardiac_arrest", "stroke", "chest_pain", "cpr"} <= emergency
    items = tm.review_items(data)
    assert len(items) == len(data["terms"])
    assert all(i["item_type"] == "terminology_mapping" and i["required_reviewers"] == 2 for i in items)
    assert all("EMERGENCY" in i["title"] for i in items if i["content"]["emergency_term"])


def test_activation_without_review_is_rejected():
    data = copy.deepcopy(tm.load())
    data["terms"][0]["translations"]["hi"]["active"] = True
    assert any("must not be active" in p for p in tm.validate(data))
    data["terms"][0]["translations"]["hi"].update(status="reviewed", reviewed_by=["a", "b"])
    assert any("safety review" in p for p in tm.validate(data))   # heart_attack is an emergency term


def test_wrong_script_and_duplicates_rejected():
    data = copy.deepcopy(tm.load())
    data["terms"][1]["translations"]["te"]["text"] = "latin only"
    data["terms"].append(copy.deepcopy(data["terms"][2]))
    problems = tm.validate(data)
    assert any("expected script" in p for p in problems) and any("duplicate id" in p for p in problems)


def test_mapping_is_not_wired_into_emergency_detection():
    import inspect
    assert "terminology_map" not in inspect.getsource(multilingual)
