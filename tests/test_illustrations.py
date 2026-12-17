"""Medical illustration governance (Phase 12, §8-§9): SVG security, licensing records, checksums, no hotlinks."""

from __future__ import annotations

import json
import subprocess  # nosec B404
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import illustrations as ill  # noqa: E402


EVIL = """<?xml version="1.0"?><?xml-stylesheet href="https://evil.example/x.css"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" onload="alert(1)" inkscape:version="1">
  <script>alert(1)</script>
  <metadata>tracking</metadata>
  <style>@import url(https://evil.example/a.css);</style>
  <foreignObject><div>html</div></foreignObject>
  <image xlink:href="https://evil.example/pixel.png" width="1" height="1"/>
  <image href="data:image/png;base64,iVBORw0KGgo=" width="1" height="1"/>
  <a href="javascript:alert(1)"><rect id="bg" fill="#ffffff" width="10" height="10" onclick="x()"/></a>
  <rect style="fill:url(https://evil.example/p)" width="1" height="1"/>
  <use href="#bg"/>
  <animate attributeName="href" to="javascript:alert(1)"/>
  <circle id="cell" fill="#cc0000" r="3"/>
</svg>"""


def test_sanitizer_removes_scripts_handlers_and_external_references():
    out = ill.sanitize_svg(EVIL)
    low = out.lower()
    for bad in ("<script", "onload", "onclick", "evil.example", "foreignobject", "javascript:", "@import", "<animate",
                "metadata", "inkscape", "xml-stylesheet"):
        assert bad not in low, bad
    assert 'href="#bg"' in out and "data:image/png;base64" in out
    assert 'fill="#cc0000"' in out


@pytest.mark.parametrize("doc", [
    '<!DOCTYPE svg [<!ENTITY a "aaaa">]><svg xmlns="http://www.w3.org/2000/svg">&a;</svg>',
    '<!DOCTYPE svg SYSTEM "file:///etc/passwd"><svg xmlns="http://www.w3.org/2000/svg"/>',
    '<html><script>x</script></html>',
    '<svg xmlns="http://www.w3.org/2000/svg"><unclosed></svg>',
])
def test_sanitizer_rejects_entities_doctypes_and_non_svg(doc):
    with pytest.raises(ill.UnsafeSVG):
        ill.sanitize_svg(doc)


def test_recolour_touches_only_listed_decorative_elements_with_palette_colours():
    svg = ill.sanitize_svg(EVIL)
    out = ill.recolour_svg(svg, {"#ffffff": "#F0E9FC"}, ["bg"])
    assert 'fill="#F0E9FC"' in out and 'fill="#cc0000"' in out  # anatomical colour preserved
    with pytest.raises(ValueError):
        ill.recolour_svg(svg, {"#ffffff": "#123456"}, ["bg"])
    with pytest.raises(ValueError):
        ill.recolour_svg(svg, {"#ffffff": "#F0E9FC"}, ["missing"])


def _rec(**kw):
    base = {"id": "x", "title": "t", "kind": "anatomical", "source_page": "https://commons.wikimedia.org/wiki/File:X",
            "download_url": "https://upload.wikimedia.org/x.png", "creator": "c", "license": "CC BY 3.0",
            "attribution": "a", "modification_permitted": True, "original_file": "x.png", "topics": [],
            "biomarkers": [], "alt": "alt", "clinical_review_status": "not_reviewed"}
    return {**base, **kw}


def test_licence_and_review_rules():
    assert ill.validate(_rec()) == []
    assert ill.validate(_rec(license="CC BY-NC-SA 4.0"))  # non-commercial rejected (e.g. OpenStax A&P 2e)
    assert ill.validate(_rec(license="CC BY-ND 4.0"))
    assert ill.validate(_rec(modification_permitted=False))
    assert ill.validate(_rec(clinical_review_status="approved"))  # no review record: refused
    assert ill.validate(_rec(download_url="http://insecure.example/x.png"))
    assert ill.validate(_rec(alt=""))


SOURCES = {a["id"]: a for a in json.loads((ROOT / "assets/illustrations/sources.json").read_text())["assets"]}
REG = json.loads((ROOT / "frontend/src/illustrations/registry.json").read_text())


def test_registry_is_complete_local_and_unreviewed_where_anatomical():
    assert REG["assets"], "no illustrations registered"
    fields = {"id", "title", "kind", "path", "alt", "creator", "license", "license_url", "attribution", "source_page",
              "download_url", "modification_permitted", "original_sha256", "modified_sha256", "topics", "biomarkers",
              "clinical_review_status"}
    for a in REG["assets"]:
        assert fields <= a.keys(), a["id"]
        assert a["path"].startswith("/static/illustrations/"), a["id"]
        assert a["license"] in ill.LICENCES
        assert len(a["alt"]) > 15
        if a["kind"] in ("anatomical", "procedural"):
            assert a["clinical_review_status"] == "not_reviewed"  # Phase 18 owns clinical review
        orig = ROOT / "assets/illustrations/originals"
        if SOURCES[a["id"]].get("original_storage") == "external":
            # Phase 18: original kept outside git, pinned by checksum; the committed web copy is pinned too
            assert len(a["original_sha256"]) == 64 and SOURCES[a["id"]]["web_sha256"] == a["modified_sha256"]
            continue
        assert any(ill.sha256(p.read_bytes()) == a["original_sha256"] for p in orig.iterdir()), a["id"]


def test_phase18_library_size_licences_and_isolation():
    assert len(REG["assets"]) >= 95
    assert {a["license"] for a in REG["assets"]} <= set(ill.LICENCES)  # no NC or ND licence
    for a in REG["assets"]:
        assert a["clinical_review_status"] == "not_reviewed", a["id"]  # nothing is approved by this project
        rec = SOURCES[a["id"]]
        if rec.get("original_storage") == "external":
            assert not rec.get("recolour"), a["id"]  # Phase 18 images keep their original colours
            assert rec["download_url"].startswith("https://thumb.wikimedia.org/") and rec["commons_original_sha1"]


def test_external_original_without_pinned_web_copy_is_rejected(monkeypatch, tmp_path):
    import json as _json

    src = _json.loads((ROOT / "assets/illustrations/sources.json").read_text())
    ext = next(a for a in src["assets"] if a.get("original_storage") == "external")
    ext["web_sha256"] = "0" * 64
    fake = tmp_path / "illustrations"
    fake.mkdir()
    (fake / "sources.json").write_text(_json.dumps({"version": 1, "note": "t", "assets": [ext]}))
    monkeypatch.setattr(ill, "SRC", fake)
    monkeypatch.delenv("ILLUSTRATION_ORIGINALS_DIR", raising=False)
    _, errs = ill.build(write=False)
    assert any("web_sha256" in e for e in errs)


def test_served_svgs_are_sanitized():
    for p in (ROOT / "static/illustrations").glob("*.svg"):
        text = p.read_text()
        assert ill.sanitize_svg(text)
        assert "<script" not in text.lower() and "http://www.w3.org/2000/svg" in text


def test_committed_registry_matches_sources():
    r = subprocess.run([sys.executable, "tools/illustrations.py", "--check"], cwd=ROOT, capture_output=True,  # nosec
                       text=True, check=False)
    assert r.returncode == 0, r.stdout + r.stderr


def test_recoloured_blood_sample_keeps_its_meaningful_layer_colours():
    svg = (ROOT / "static/illustrations/blood-components.svg").read_text().lower()
    for colour in ("#ecf7d5", "#a5aeb5", "#a66b49"):  # plasma, white cells and platelets, red cells
        assert colour in svg
    assert "#101828" in svg and "viewbox=" in svg


# Phase 18 §19: educational condition topics map to illustrations by knowledge condition id. Aliases are naming
# equivalences only (no clinical judgement); topical links are left to the clinician review of illustrations.
CONDITION_TAG_ALIASES = {"sudden_cardiac_arrest": "cardiac_arrest", "myocardial_infarction": "heart_attack",
                         "dyslipidaemia": "dyslipidemia", "peripheral_artery_disease": "peripheral_arterial_disease",
                         "aortic_aneurysm": "aortic_disease", "parkinsons": "parkinsons_disease",
                         "endometrial_cancer": "uterine_cancer", "diabetic_retinopathy": "diabetes_complications"}


def test_phase18_condition_topics_use_knowledge_condition_ids():
    from preventvital.knowledge.profiles import CONDITIONS
    assert set(CONDITION_TAG_ALIASES.values()) <= set(CONDITIONS)
    mapped = set()
    for rec in SOURCES.values():
        for tag, condition in CONDITION_TAG_ALIASES.items():
            if tag in rec["topics"]:
                assert condition in rec["topics"], (rec["id"], tag)
        mapped |= set(rec["topics"]) & set(CONDITIONS)
    # every Tier 1 cardiovascular emergency topic with an illustration is reachable from its education page
    assert {"cardiac_arrest", "heart_attack", "coronary_artery_disease", "heart_failure", "hypertension"} <= mapped
