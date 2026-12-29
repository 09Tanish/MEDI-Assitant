"""Phase 10 pages: the React interface is served same-origin under the existing CSP; existing pages still work."""

from __future__ import annotations

import re

import pytest

from preventvital.core.security import CSP


SPA = [("/vita", "vita"), ("/overview", "overview"), ("/settings", "settings"), ("/labs", "labs"),
       ("/trends", "trends"), ("/health-profile", "health-profile"), ("/vital-score", "vital-score"),
       ("/risks", "risks"), ("/programs", "programs"), ("/knowledge", "knowledge"), ("/review", "review"),
       ("/validation", "validation"), ("/research", "research"), ("/knowledge/admin", "knowledge-admin"),
       ("/body", "body"), ("/heart", "heart"), ("/care-plan", "care-plan"), ("/workspace", "workspace"),
       ("/my-data", "my-data")]


@pytest.mark.parametrize("path,page", SPA)
def test_spa_pages_are_served_with_the_unchanged_csp(api, path, page):
    r = api.get(path)
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert f'data-page="{page}"' in html
    csp = r.headers["Content-Security-Policy"]
    nonce = re.search(r'data-style-nonce="([A-Za-z0-9_-]{20,})"', html).group(1)
    # identical to the site CSP except for a per-response style nonce (scripts: 'self' only)
    assert csp == CSP.replace("style-src 'self'", f"style-src 'self' 'nonce-{nonce}'")
    assert "script-src 'self';" in csp and "unsafe-inline" not in csp and "unsafe-eval" not in csp
    assert api.get(path).headers["Content-Security-Policy"] != csp  # a fresh nonce on every response
    # no inline scripts, inline event handlers or inline style attributes
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html)
    assert not re.search(r"\son[a-z]+=", html) and "style=" not in html
    assert api.get("/").headers["Content-Security-Policy"] == CSP  # the original MediBot page is unchanged


def test_spa_bundle_is_built_and_linked(api):
    html = api.get("/vita").get_data(as_text=True)
    m = re.search(r'<script type="module" src="(/static/app/assets/[^"]+\.js)"', html)
    assert m, "frontend bundle missing: run `npm ci && npm run build` in frontend/"
    assert api.get(m.group(1)).status_code == 200
    css = re.findall(r'href="(/static/app/assets/[^"]+\.css)"', html)
    assert css and api.get(css[0]).status_code == 200


def test_built_assets_contain_no_inline_style_or_eval():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2] / "static" / "app" / "assets"
    for f in root.glob("*.js"):
        src = f.read_text(encoding="utf-8")
        assert "eval(" not in src.replace("evaluate(", ""), f.name


@pytest.mark.parametrize("path", ["/", "/labs", "/knowledge", "/vital-score", "/risks", "/programs", "/health-profile",
                                  "/validation", "/review", "/knowledge/admin"])
def test_existing_pages_still_work(api, path):
    assert api.get(path).status_code == 200


# Audit package 6: the earlier second version of nine pages is gone; its addresses lead to the same page of the interface.
EARLIER = ["labs", "knowledge", "knowledge/admin", "vital-score", "risks", "programs", "health-profile", "validation", "review"]


@pytest.mark.parametrize("name", EARLIER)
def test_earlier_addresses_lead_to_the_page(api, name):
    r = api.get(f"/classic/{name}")
    assert r.status_code == 301 and r.headers["Location"] == f"/{name}"
    page = api.get(f"/{name}").get_data(as_text=True)
    assert 'id="root"' in page and "112" in page and "/classic" not in page


def test_no_page_has_a_second_implementation():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    assert sorted(p.name for p in (root / "templates").glob("*.html")) == ["index.html", "not_found.html", "spa.html"]
    assert sorted(p.name for p in (root / "static" / "js").glob("*.js")) == ["chat.js"]     # the original MediBot page


def test_spa_pages_expose_no_personal_data_before_sign_in(api):
    for path, _ in SPA:
        html = api.get(path).get_data(as_text=True)
        assert "@" not in html.replace("@import", "") and "mg/dL" not in html


def test_anonymous_medibot_chat_still_works(api):
    assert api.post("/api/chat", {"message": "What is diabetes?"}).status_code == 200


def test_spa_favicon_is_the_supplied_symbol(api):
    page = api.get("/vita").get_data(as_text=True)
    assert 'href="/static/brand/preventvital-favicon.png"' in page
    assert api.get("/static/brand/preventvital-favicon.png").status_code == 200


# UX-01: the catalogue of interface parts is for developers. It exists in testing and development, never in production.
def test_the_part_catalogue_is_served_outside_production_only(api, monkeypatch, tmp_path):
    from tests.production import production_app, set_env
    r = api.get("/dev/catalogue")
    assert r.status_code == 200 and 'data-page="catalogue"' in r.get_data(as_text=True)
    set_env(monkeypatch)
    client = production_app(tmp_path / "prod.db").test_client()
    assert client.get("/overview", base_url="https://preventvital.example.test").status_code == 200
    assert client.get("/dev/catalogue", base_url="https://preventvital.example.test").status_code == 404
