"""Audit package 3 (AUD-03-004): simulated photos with strong, uneven light. Synthetic only; no real photo was used.

    python docs/audit/scripts/package3_shadows.py freeze                 # writes datasets/package3_shadows_v1.json
    PYTHONPATH=<code tree> python docs/audit/scripts/package3_shadows.py dev|test OUT.json

`dev` pages are the audit's own (lab_docs.py); `test` pages are other designs with other light, frozen before the reader
was changed and read once afterwards. Author: AI developer agent, who is also the implementer: not independent.
The finding asks for 100 real, consented photos. This is not that measurement and cannot replace it.
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = [".", "tools", "docs/audit/scripts"]
import numpy as np  # noqa: E402

D = Path("docs/audit/datasets/package3_shadows_v1.json")
LIGHTS = ("ramp_down", "ramp_across", "ramp_corner", "soft_hand", "phone_edge", "fold")
PLACES = ("flat", "on_desk")
DEV = [("dev", panel, light, place, i) for i, (panel, light, place) in enumerate(
    (p, x, w) for x in LIGHTS for w in PLACES for p in ("sugar", "lipid", "thyroid"))]
TEST = [("test", panel, light, place, 500 + i) for i, (panel, light, place) in enumerate(
    (p, x, w) for x in LIGHTS for w in PLACES for p in ("sugar", "lipid", "mixed"))]


def sheet(split: str, panel: str, seed: int):
    """One printed page at 170 dpi and its expected rows."""
    if split == "dev":
        import lab_docs as L
        rows = {"sugar": L.A, "lipid": L.B, "thyroid": L.T}[panel]
        page = L.page(("sections", "dotted")[seed % 2], rows)[0]
    else:
        import package3_layouts as P
        rows = P.PANELS[panel]
        pg = P.Page()
        P.furniture(pg)
        P.footer(pg, P.body(pg, ("control_table", "control_colon")[seed % 2], rows))
        page = pg.p
    px = page.get_pixmap(dpi=170)
    return np.frombuffer(px.samples, np.uint8).reshape(px.height, px.width, px.n)[..., :3].copy(), rows


def light_map(kind: str, h: int, w: int, rs) -> np.ndarray:
    """Share of the light that reaches each point, 1.0 = full."""
    import cv2
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dark = rs.uniform(0.45, 0.65)
    if kind.startswith("ramp"):
        d = {"ramp_down": yy / h, "ramp_across": xx / w, "ramp_corner": (xx / w + yy / h) / 2}[kind]
        return dark + (1 - dark) * (d if rs.random() < 0.5 else 1 - d)
    if kind == "soft_hand":
        cx, cy = rs.uniform(0.2, 0.8) * w, rs.uniform(0.25, 0.7) * h
        return 1 - (1 - dark) * np.exp(-(((xx - cx) / (0.30 * w)) ** 2 + ((yy - cy) / (0.22 * h)) ** 2))
    if kind == "phone_edge":                      # a phone held over the sheet: a straight, fairly sharp shadow
        a, c = rs.uniform(-0.25, 0.25), rs.uniform(0.35, 0.6)
        m = np.where(yy / h + a * (xx / w - 0.5) < c, dark, 1.0).astype(np.float32)
        return cv2.GaussianBlur(m, (0, 0), 6)
    c = rs.uniform(0.4, 0.6)                      # fold: the light changes at a crease across the sheet
    return np.where(yy / h < c, 1.0, dark + 0.10 * (yy / h - c)).astype(np.float32)


def photo(split: str, panel: str, light: str, place: str, seed: int) -> tuple[bytes, list[dict]]:
    import cv2
    rs = np.random.default_rng(seed)
    page, rows = sheet(split, panel, seed)
    h, w = page.shape[:2]
    if place == "on_desk":
        H, W = int(h * 1.16), int(w * 1.2)
        desk = cv2.GaussianBlur(np.clip(rs.normal(rs.uniform(60, 125), 20, (H, W, 3)), 0, 255).astype(np.float32), (0, 0), 5)
        ox, oy, j = (W - w) / 2, (H - h) / 2, rs.uniform(-0.03, 0.03, (4, 2)) * [w, h]
        quad = np.float32([[ox, oy], [ox + w, oy], [ox + w, oy + h], [ox, oy + h]]) + j.astype(np.float32)
        m = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), quad)
        mask = cv2.warpPerspective(np.full((h, w), 255, np.uint8), m, (W, H))
        page = np.where(mask[..., None] > 0, cv2.warpPerspective(page, m, (W, H), flags=cv2.INTER_CUBIC), desk)
        h, w = H, W
    img = page.astype(np.float32) * 0.96 * light_map(light, h, w, rs)[..., None] + rs.normal(0, 4, (h, w, 3))
    img = cv2.GaussianBlur(np.clip(img, 0, 255).astype(np.uint8), (0, 0), 0.7)
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes(), rows


def one(a) -> dict:
    import evaluate_phase21 as E
    from package3_layouts import key, name_key, same_name
    data, rows = photo(*a)
    o = E.run_v2(data, "x.jpg")
    unread = (o.get("analysis") or {}).get("unread_lines") or {}
    got = [(name_key(x["name"]), key(x["value"]), bool(x["needs_review"])) for x in o["observations"]]
    read = sum(any(v == key(r["value"]) and same_name(name_key(r["name"]), n) for n, v, _ in got) for r in rows)
    right = {key(r["value"]) for r in rows}
    wrong = [g for g in got if g[1] not in right]
    return {"panel": a[1], "light": a[2], "place": a[3], "refused": o["failed"], "rows": len(rows), "read": read,
            "wrong": len(wrong), "wrong_not_flagged": sum(not g[2] for g in wrong),
            "silent": read < len(rows) and not o["failed"] and not unread.get("lines")}


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        D.write_text(json.dumps({"version": "package3_shadows_v1", "author": "AI developer agent; synthetic; not independent",
                                 "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                                 "page_designs_sha256": hashlib.sha256(Path("docs/audit/scripts/package3_layouts.py").read_bytes()).hexdigest(),
                                 "test": TEST}, indent=0) + "\n")
        print(len(TEST), "photos")
        sys.exit()
    frozen = json.loads(D.read_text())
    if sys.argv[1] == "test":
        assert frozen["test"] == [list(t) for t in TEST], "photos changed after freezing"
        assert frozen["script_sha256"] == hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "script changed after freezing"
    with cf.ProcessPoolExecutor(4) as ex:
        out = list(ex.map(one, TEST if sys.argv[1] == "test" else DEV))
    tot = lambda g: {"photos": len(g), "refused": sum(bool(d["refused"]) for d in g), "rows": sum(d["rows"] for d in g),   # noqa: E731
                     "read": sum(d["read"] for d in g), "wrong": sum(d["wrong"] for d in g),
                     "wrong_not_flagged": sum(d["wrong_not_flagged"] for d in g),
                     "missing_without_a_sign": sum(d["silent"] for d in g)}
    res = {"split": sys.argv[1], "total": tot(out), "by_light": {x: tot([d for d in out if d["light"] == x]) for x in LIGHTS},
           "by_place": {x: tot([d for d in out if d["place"] == x]) for x in PLACES}, "photos": out}
    Path(sys.argv[2]).write_text(json.dumps(res, indent=1) + "\n")
    for k, v in {**res["by_light"], **res["by_place"], "TOTAL": res["total"]}.items():
        print(f"{k:12}", " ".join(f"{a}={b}" for a, b in v.items()))
