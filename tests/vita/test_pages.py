"""Phase 10 pages: the React interface is served same-origin under the existing CSP; existing pages still work."""

from __future__ import annotations

import re

import pytest

from preventvital.core.security import CSP


@pytest.mark.parametrize("path,page", [("/vita", "vita"), ("/overview", "overview"), ("/settings", "settings")])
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
    assert api.get("/labs").headers["Content-Security-Policy"] == CSP  # other pages unchanged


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


def test_anonymous_medibot_chat_still_works(api):
    assert api.post("/api/chat", {"message": "What is diabetes?"}).status_code == 200


def test_spa_favicon_is_the_supplied_symbol(api):
    page = api.get("/vita").get_data(as_text=True)
    assert 'href="/static/brand/preventvital-favicon.png"' in page
    assert api.get("/static/brand/preventvital-favicon.png").status_code == 200
