"""Medical illustration registry builder (Phase 12, §8-§9).

Inputs (committed):
  assets/illustrations/sources.json   one record per asset: source page, download URL, creator, licence, ...
  assets/illustrations/originals/     the files exactly as downloaded (never modified; sha256 recorded)
Outputs (committed, generated):
  static/illustrations/<id>.<ext>     web copies served same-origin: raster images resized to WebP; SVGs sanitized
                                      and, only where the record allows it, decorative background colours remapped
  frontend/src/illustrations/registry.json   what the app reads (licence, attribution, alt text, review status)

  python tools/illustrations.py          build
  python tools/illustrations.py --check  verify originals, outputs and registry are consistent (CI)

No network access: acquisition is a separate, recorded, manual step (see docs/design/MEDICAL_ILLUSTRATION_REGISTRY.md).

Phase 18: records with "original_storage": "external" keep the original out of git (the 86 Phase 18 originals are
50 MB). Their record pins the exact download URL, the original's sha256 and the Commons sha1 of the full-resolution
file, and the committed web copy is pinned by "web_sha256". Point ILLUSTRATION_ORIGINALS_DIR at a folder holding
the downloaded originals to rebuild or re-verify them:

  ILLUSTRATION_ORIGINALS_DIR=/path python tools/illustrations.py --verify-originals
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sys
import xml.etree.ElementTree as ET  # nosec B405 - input is rejected before parsing if it has a DOCTYPE/ENTITY
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets" / "illustrations"
OUT = ROOT / "static" / "illustrations"
REGISTRY = ROOT / "frontend" / "src" / "illustrations" / "registry.json"
WEB_PATH = "/static/illustrations/"
MAX_EDGE = 720

# Licences that permit use in this product AND modification. Non-commercial (NC) and no-derivatives (ND) licences
# are rejected: PreventVital may be used commercially and web copies are resized or recoloured.
LICENCES = {
    "Public domain": "https://creativecommons.org/publicdomain/mark/1.0/",
    "CC0 1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC BY 3.0": "https://creativecommons.org/licenses/by/3.0/",
    "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
}
KINDS = {"anatomical", "procedural", "decorative", "icon"}
REVIEW = {"not_reviewed", "approved", "not_applicable"}
REQUIRED = ["id", "title", "kind", "source_page", "download_url", "creator", "license", "attribution",
            "modification_permitted", "original_file", "topics", "biomarkers", "alt", "clinical_review_status"]
# PreventVital palette (brand tokens). Only these may be introduced by a recolour.
PALETTE = {"#F0E9FC", "#EAF6FF", "#7025B5", "#075BD5", "#EC289C", "#00BDE8", "#101828", "#FFFFFF"}

SVG_NS = "http://www.w3.org/2000/svg"
XLINK = "{http://www.w3.org/1999/xlink}href"
FORBIDDEN_TAGS = {"script", "foreignObject", "iframe", "object", "embed", "audio", "video", "animate", "set",
                  "animateMotion", "animateTransform", "handler", "listener"}
SAFE_DATA = re.compile(r"^data:image/(png|jpeg|gif|webp);base64,[A-Za-z0-9+/=\s]+$")
EXTERNAL_CSS = re.compile(r"@import|url\(\s*['\"]?(?!#)[^)]*\)|expression\(|javascript:", re.I)


class UnsafeSVG(ValueError):
    pass


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def sanitize_svg(text: str) -> str:
    """Return a safe SVG: no DTD/entities, scripts, event handlers, external references, foreign content or
    animation. Raises UnsafeSVG when the document cannot be made safe (DOCTYPE/ENTITY, not an <svg> root)."""
    if re.search(r"<!DOCTYPE|<!ENTITY", text, re.I):
        raise UnsafeSVG("DOCTYPE/ENTITY declarations are not allowed")
    text = re.sub(r"<\?(?!xml\s)[^>]*\?>", "", text)  # processing instructions (xml-stylesheet etc.)
    ET.register_namespace("", SVG_NS)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    try:
        root = ET.fromstring(text)  # nosec B314 - DOCTYPE/ENTITY rejected above; expat fetches nothing external
    except ET.ParseError as e:
        raise UnsafeSVG(f"not well-formed: {e}") from e
    if _local(root.tag) != "svg":
        raise UnsafeSVG("root element is not <svg>")
    _clean(root)
    return ET.tostring(root, encoding="unicode")


def _clean(el: ET.Element) -> None:
    for child in list(el):
        tag = _local(child.tag) if isinstance(child.tag, str) else ""
        # Drop forbidden elements and editor metadata in foreign namespaces (Inkscape, Sodipodi, RDF...).
        foreign = isinstance(child.tag, str) and child.tag.startswith("{") and not child.tag.startswith("{" + SVG_NS)
        if not tag or tag in FORBIDDEN_TAGS or tag == "metadata" or foreign:
            el.remove(child)
            continue
        if tag == "style" and child.text and EXTERNAL_CSS.search(child.text):
            el.remove(child)
            continue
        _clean(child)
    for k in list(el.attrib):
        name = _local(k).lower()
        v = el.attrib[k].strip()
        if name.startswith("on") or (k.startswith("{") and not k.startswith("{http://www.w3.org/")):
            del el.attrib[k]
        elif name == "href" or k == XLINK:
            if not (v.startswith("#") or SAFE_DATA.match(v)):
                del el.attrib[k]
        elif name == "style" and EXTERNAL_CSS.search(v):
            del el.attrib[k]
        elif EXTERNAL_CSS.search(v) and "url(" in v.lower():
            del el.attrib[k]


def recolour_svg(text: str, mapping: dict[str, str], element_ids: list[str]) -> str:
    """Remap fill colours ONLY on the listed (decorative/background) element ids. Anatomical structures are never
    touched; target colours must be PreventVital palette colours."""
    for target in mapping.values():
        if target.upper() not in PALETTE:
            raise ValueError(f"{target} is not a PreventVital palette colour")
    root = ET.fromstring(text)  # nosec B314 - already sanitized
    found = set()
    for el in root.iter():
        if el.get("id") in element_ids:
            found.add(el.get("id"))
            for attr in ("fill", "stroke", "style"):
                v = el.get(attr)
                if v:
                    for a, b in mapping.items():
                        v = re.sub(re.escape(a), b, v, flags=re.I)
                    el.set(attr, v)
    missing = set(element_ids) - found
    if missing:
        raise ValueError(f"recolour targets not found: {sorted(missing)}")
    return ET.tostring(root, encoding="unicode")


def responsive_svg(text: str) -> str:
    """Add a viewBox (from the numeric width/height) when missing, so the image scales with its container."""
    root = ET.fromstring(text)  # nosec B314 - already sanitized
    if root.get("viewBox") is None:
        w = re.match(r"[\d.]+", root.get("width", ""))
        h = re.match(r"[\d.]+", root.get("height", ""))
        if w and h:
            root.set("viewBox", f"0 0 {w.group(0)} {h.group(0)}")
    return ET.tostring(root, encoding="unicode")


def validate(rec: dict) -> list[str]:
    errs = [f"{rec.get('id')}: missing {k}" for k in REQUIRED if rec.get(k) in (None, "")]
    if rec.get("license") not in LICENCES:
        errs.append(f"{rec.get('id')}: licence {rec.get('license')!r} not permitted")
    if rec.get("modification_permitted") is not True:
        errs.append(f"{rec.get('id')}: modification not permitted")
    if rec.get("kind") not in KINDS:
        errs.append(f"{rec.get('id')}: bad kind")
    if rec.get("clinical_review_status") not in REVIEW:
        errs.append(f"{rec.get('id')}: bad review status")
    if rec.get("kind") in ("anatomical", "procedural") and rec.get("clinical_review_status") == "approved" \
            and not rec.get("clinical_review_record"):
        errs.append(f"{rec.get('id')}: 'approved' needs a clinical_review_record")
    if rec.get("recolour") and rec.get("kind") not in ("decorative", "icon", "anatomical"):
        errs.append(f"{rec.get('id')}: recolour not allowed for this kind")
    if not str(rec.get("download_url", "")).startswith("https://"):
        errs.append(f"{rec.get('id')}: download_url must be https")
    return errs


def web_copy(rec: dict, original: bytes) -> tuple[str, bytes]:
    name = rec["original_file"].lower()
    if name.endswith(".svg"):
        svg = sanitize_svg(original.decode("utf-8"))
        if rec.get("recolour"):
            svg = recolour_svg(svg, rec["recolour"]["map"], rec["recolour"]["element_ids"])
        return "svg", (responsive_svg(svg) + "\n").encode("utf-8")
    from PIL import Image
    im = Image.open(io.BytesIO(original))
    im.load()
    im = im.convert("RGBA") if im.mode in ("P", "LA", "RGBA") else im.convert("RGB")
    im.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=82, method=6)  # re-encoding also drops embedded metadata
    return "webp", buf.getvalue()


def build(write: bool = True) -> tuple[dict, list[str]]:
    sources = json.loads((SRC / "sources.json").read_text())
    errs: list[str] = []
    assets, files = [], {}
    seen = set()
    for rec in sources["assets"]:
        errs += validate(rec)
        if rec["id"] in seen:
            errs.append(f"{rec['id']}: duplicate id")
        seen.add(rec["id"])
        external = rec.get("original_storage") == "external"
        p = _original_path(rec)
        if external and not rec.get("original_sha256"):
            errs.append(f"{rec['id']}: external original needs original_sha256")
            continue
        if p is None:
            if not external:
                errs.append(f"{rec['id']}: original missing")
                continue
            # external original not available here: use the committed web copy, pinned by its checksum
            ext = "svg" if rec["original_file"].lower().endswith(".svg") else "webp"
            out_name = f"{rec['id']}.{ext}"
            served = OUT / out_name
            if not served.exists() or sha256(served.read_bytes()) != rec.get("web_sha256"):
                errs.append(f"{rec['id']}: committed web copy missing or not the pinned web_sha256")
                continue
            web, original_sha = served.read_bytes(), rec["original_sha256"]
        else:
            original = p.read_bytes()
            original_sha = sha256(original)
            if rec.get("original_sha256") and rec["original_sha256"] != original_sha:
                errs.append(f"{rec['id']}: original checksum changed")
            ext, web = web_copy(rec, original)
            out_name = f"{rec['id']}.{ext}"
            if external and rec.get("web_sha256") and rec["web_sha256"] != sha256(web):
                errs.append(f"{rec['id']}: rebuilt web copy differs from the pinned web_sha256")
        files[out_name] = web
        assets.append({
            "id": rec["id"], "title": rec["title"], "kind": rec["kind"], "path": WEB_PATH + out_name,
            "alt": rec["alt"], "creator": rec["creator"], "license": rec["license"],
            "license_url": LICENCES.get(rec["license"], ""), "attribution": rec["attribution"],
            "source_page": rec["source_page"], "download_url": rec["download_url"],
            "modification_permitted": rec["modification_permitted"],
            "modified": True, "modifications": rec.get("modifications_note") or "Resized and re-encoded for the web",
            "original_sha256": original_sha, "modified_sha256": sha256(web),
            "topics": rec["topics"], "biomarkers": rec["biomarkers"],
            "clinical_review_status": rec["clinical_review_status"],
        })
    reg = {"version": 1, "generated_by": "tools/illustrations.py",
           "note": "Generated. Edit assets/illustrations/sources.json and rebuild.", "assets": assets}
    if write and not errs:
        OUT.mkdir(parents=True, exist_ok=True)
        for old in OUT.glob("*"):
            if old.name not in files:
                old.unlink()
        for n, b in files.items():
            (OUT / n).write_bytes(b)
        REGISTRY.write_text(json.dumps(reg, indent=1) + "\n")
    return reg, errs


def _original_path(rec: dict) -> Path | None:
    dirs = [SRC / "originals"]
    if os.environ.get("ILLUSTRATION_ORIGINALS_DIR"):
        dirs.insert(0, Path(os.environ["ILLUSTRATION_ORIGINALS_DIR"]))
    for d in dirs:
        p = d / rec["original_file"]
        if p.is_file():
            return p
    return None


def verify_originals() -> list[str]:
    """Every external original present in ILLUSTRATION_ORIGINALS_DIR matches its pinned checksum."""
    sources = json.loads((SRC / "sources.json").read_text())
    errs, seen = [], 0
    for rec in sources["assets"]:
        if rec.get("original_storage") != "external":
            continue
        p = _original_path(rec)
        if p is None:
            errs.append(f"{rec['id']}: original not found")
            continue
        seen += 1
        if sha256(p.read_bytes()) != rec["original_sha256"]:
            errs.append(f"{rec['id']}: original checksum mismatch")
    print(f"verified {seen} external originals")
    return errs


def check() -> list[str]:
    reg, errs = build(write=False)
    if not REGISTRY.exists():
        return errs + ["registry.json missing"]
    committed = json.loads(REGISTRY.read_text())
    if committed != reg:
        errs.append("registry.json is out of date: run python tools/illustrations.py")
    for a in committed["assets"]:
        f = OUT / a["path"].rsplit("/", 1)[1]
        if not f.exists() or sha256(f.read_bytes()) != a["modified_sha256"]:
            errs.append(f"{a['id']}: served file missing or checksum mismatch")
        if a["path"].startswith(("http:", "https:", "//")):
            errs.append(f"{a['id']}: hotlinked path")
    return errs


def main() -> int:
    if "--verify-originals" in sys.argv:
        errs = verify_originals()
    elif "--check" in sys.argv:
        errs = check()
    else:
        _, errs = build()
    for e in errs:
        print("ERROR", e)
    if not errs:
        print("originals OK" if "--verify-originals" in sys.argv else "illustrations OK" if "--check" in sys.argv
              else f"built {REGISTRY.relative_to(ROOT)}")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
