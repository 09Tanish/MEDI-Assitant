"""
Controlled acquisition of permitted medical source documents (PR 8).

Only explicitly allowlisted HTTPS hosts are fetched, and only for sources listed in a reviewed
manifest (`knowledge/manifests/*.json`). This is not a crawler: nothing follows links found in pages.

SSRF and safety controls (each one has a test):
  * https only, port 443 only, no credentials in the URL, no IP-literal hosts;
  * exact host allowlist (`ALLOWED_HOSTS`, narrowed further per manifest);
  * the host is resolved when local DNS is available, and any private, loopback, link-local,
    reserved or multicast address is refused. When the environment resolves names through an
    egress proxy (no local DNS), the allowlist is the control and the result records it;
  * redirects are not followed automatically: at most `MAX_REDIRECTS`, each target re-validated;
  * a response-size cap is enforced while streaming, with connect and read timeouts;
  * the content type must match what the manifest expects (HTML, XML, JSON, PDF or plain text);
  * HTML is parsed with the standard-library tokenizer: no scripts run, nothing is fetched from it;
  * extracted text is screened for instruction-like content (prompt injection) before chunking.

Acquired content is saved as a JSON corpus document with full provenance and a SHA-256 of the
exact bytes received, so ingestion and indexing are reproducible offline.
"""

from __future__ import annotations

import hashlib
import html
import ipaddress
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser

from .documents import INSTRUCTION_PATTERNS, normalize_text

# Publishers whose reuse terms were checked (see docs/research/EVIDENCE_REGISTER.md, "Licensing inventory").
ALLOWED_HOSTS = frozenset(
    {
        "medlineplus.gov",  # NLM: federal works are public domain; A.D.A.M./ASHP content is excluded
        "wsearch.nlm.nih.gov",  # MedlinePlus health-topic web service (same licence as MedlinePlus)
        "www.cdc.gov",  # public domain with listed exceptions (third-party images, partner material)
        "www.cancer.gov",  # NCI: text free of copyright, credit NCI
        "eutils.ncbi.nlm.nih.gov",  # PubMed bibliographic metadata only (abstracts are not stored)
        "www.who.int",  # WHO copyright: read for original summaries only, never stored verbatim
        "www.ilcor.org",  # metadata only
        "pmc-oa-opendata.s3.amazonaws.com",  # PMC Open Access subset: per-article licence metadata and text
        # PR 8B
        "www.nhlbi.nih.gov",  # NHLBI: US federal work (17 U.S.C. 105); text only, images never stored
        "www.niddk.nih.gov",  # NIDDK: "copyright free ... acknowledge NIDDK" (niddk.nih.gov/copyright, May 2024)
        # NIMH: "The information on our website ... is in the public domain. You may copy and reuse it without
        # permission" (nimh.nih.gov/site-info/policies, checked 2026-12-20)
        "www.nimh.nih.gov",
        # Phase 18: Indian government publishers. Their website terms permit reproduction free of charge with
        # prominent acknowledgement, accurately and not in a misleading context; third-party material is excluded
        # (icmr.gov.in/terms-conditions and nhm.gov.in Copyright Policy, both read 2026-12-17). [LEGAL]
        "www.icmr.gov.in",
        "nhm.gov.in",
    }
)
CONTENT_TYPES = {
    "html": ("text/html", "application/xhtml+xml"),
    "xml": ("text/xml", "application/xml"),
    "json": ("application/json",),
    "pdf": ("application/pdf",),
    "text": ("text/plain",),
    # Object storage (the PMC Open Access bucket) labels every object as octet-stream; the caller must parse
    # and validate the body (JSON metadata, JATS XML or plain text) before using it.
    "object": ("binary/octet-stream", "application/octet-stream"),
}
MAX_REDIRECTS = 3
MAX_BYTES = 5 * 1024 * 1024
PDF_MAX_BYTES = 16 * 1024 * 1024  # Phase 18: national guidelines/manuals are 7-13 MB (mostly images, which are dropped)
PDF_MAX_PAGES = 400
# Phase 18B (bounded exception): a named record may raise its own byte cap up to this ceiling, and only together with
# an explicit page range, so a large official PDF can be read section by section. The global PDF_MAX_BYTES is
# unchanged; see docs/security/MEDICAL_SOURCE_INTEGRITY.md and change record CHG-2026-009.
PDF_RECORD_MAX_BYTES_CEILING = 32 * 1024 * 1024
TIMEOUT_SECONDS = 25
USER_AGENT = "PreventVital-knowledge-acquisition/1.0 (manifest-listed sources only)"


class AcquisitionError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message


@dataclass
class Fetched:
    url: str  # final URL after validated redirects
    status: int
    content_type: str
    data: bytes
    checksum: str
    redirects: list[str] = field(default_factory=list)
    resolution: str = "local_dns"  # local_dns | egress_proxy


# ------------------------------------------------------------------ URL validation
def _blocked_ip(ip: ipaddress._BaseAddress) -> bool:
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
        or (isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None and _blocked_ip(ip.ipv4_mapped))
    )


def _proxy_configured() -> bool:
    return bool(urllib.request.getproxies().get("https"))


def validate_url(url: str, allowed_hosts: frozenset[str] | set[str] = ALLOWED_HOSTS, *, resolver=None) -> str:
    """Return how the host was checked ('local_dns' or 'egress_proxy'); raise AcquisitionError if refused."""
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError as exc:
        raise AcquisitionError("invalid_url", "The URL could not be parsed.") from exc
    if parts.scheme != "https":
        raise AcquisitionError("https_required", "Only https:// sources can be acquired.")
    if parts.username or parts.password or "@" in parts.netloc:
        raise AcquisitionError("credentials_in_url", "URLs with credentials are refused.")
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        raise AcquisitionError("invalid_url", "The URL has no host.")
    try:
        if parts.port not in (None, 443):
            raise AcquisitionError("port_not_allowed", "Only the default HTTPS port is allowed.")
    except ValueError as exc:
        raise AcquisitionError("invalid_url", "The URL has an invalid port.") from exc
    try:
        ipaddress.ip_address(host.strip("[]"))
        raise AcquisitionError("ip_literal_refused", "IP-address hosts are refused; use an allowlisted name.")
    except ValueError:
        pass
    if host not in allowed_hosts:
        raise AcquisitionError("host_not_allowlisted", f"{host} is not an allowlisted source host.")
    resolver = resolver or socket.getaddrinfo
    try:
        infos = resolver(host, 443, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, OSError):
        if _proxy_configured():
            return "egress_proxy"  # names are resolved by the egress proxy; the allowlist is the control
        raise AcquisitionError("dns_failed", f"{host} could not be resolved.") from None
    for info in infos:
        if _blocked_ip(ipaddress.ip_address(info[4][0])):
            raise AcquisitionError("private_address", f"{host} resolves to a non-public address.")
    return "local_dns"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401 - urllib hook
        return None


def fetch(
    url: str,
    expect: str = "html",
    *,
    allowed_hosts: frozenset[str] | set[str] = ALLOWED_HOSTS,
    max_bytes: int = MAX_BYTES,
    timeout: float = TIMEOUT_SECONDS,
    opener=None,
    resolver=None,
) -> Fetched:
    if expect not in CONTENT_TYPES:
        raise AcquisitionError("unsupported_type", f"Unsupported expected type {expect}.")
    opener = opener or urllib.request.build_opener(_NoRedirect)
    redirects: list[str] = []
    current = url
    while True:
        resolution = validate_url(current, allowed_hosts, resolver=resolver)
        req = urllib.request.Request(
            current, headers={"User-Agent": USER_AGENT, "Accept": ", ".join(CONTENT_TYPES[expect])}
        )
        try:
            resp = opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as exc:
            if exc.code in (301, 302, 303, 307, 308):
                target = exc.headers.get("Location")
                if not target:
                    raise AcquisitionError("bad_redirect", "Redirect without a location.") from exc
                if len(redirects) >= MAX_REDIRECTS:
                    raise AcquisitionError("too_many_redirects", "Too many redirects.") from exc
                current = urllib.parse.urljoin(current, target)
                redirects.append(current)
                continue
            raise AcquisitionError("http_error", f"HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise AcquisitionError("network_error", f"{type(exc).__name__}") from exc
        with resp:
            ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ctype not in CONTENT_TYPES[expect]:
                raise AcquisitionError("content_type_mismatch", f"Expected {expect}, got {ctype or 'none'}.")
            declared = resp.headers.get("Content-Length")
            if declared and declared.isdigit() and int(declared) > max_bytes:
                raise AcquisitionError("too_large", "The response is larger than the allowed size.")
            buf = bytearray()
            while True:
                part = resp.read(65536)
                if not part:
                    break
                buf.extend(part)
                if len(buf) > max_bytes:
                    raise AcquisitionError("too_large", "The response is larger than the allowed size.")
            data = bytes(buf)
            if expect == "pdf" and not data.startswith(b"%PDF-"):
                raise AcquisitionError("content_type_mismatch", "The body is not a PDF.")
            return Fetched(current, resp.status, ctype, data, hashlib.sha256(data).hexdigest(), redirects, resolution)


# ------------------------------------------------------------------ PDF extraction (Phase 18)
def pdf_heading_sections(
    data: bytes, *, max_pages: int = PDF_MAX_PAGES, max_heading: int = 90, drop_headings: tuple[str, ...] = (),
    page_range: tuple[int, int] | None = None,
) -> list[dict]:
    """Split a PDF into sections at the headings the document itself prints.

    A line is a heading when it is short and mostly letters and is set larger than the body text, or bold and in
    capitals, or in capitals at body size. No heading is invented: a section without a printed heading keeps
    heading None. Only text is read; images, annotations, attachments, scripts and links are ignored, and nothing
    in the PDF is executed or fetched. Multi-column flowcharts can come out in reading order that mixes adjacent
    boxes; that limitation is recorded in docs/research/EVIDENCE_LIFECYCLE.md.
    """
    import pymupdf

    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 - any parser failure is a refusal
        raise AcquisitionError("corrupt_pdf", "The PDF could not be read.") from exc
    with doc:
        if doc.needs_pass:
            raise AcquisitionError("encrypted_pdf", "Password-protected PDFs are not acquired.")
        if doc.page_count > max_pages:
            raise AcquisitionError("too_many_pages", f"PDFs may have at most {max_pages} pages.")
        lines: list[tuple[int, str, float, bool]] = []
        first, last = page_range or (1, doc.page_count)
        if not 1 <= first <= last <= doc.page_count:
            raise AcquisitionError("bad_page_range", "The requested page range is outside the document.")
        for pno, page in enumerate(doc, start=1):
            if not first <= pno <= last:
                continue
            for block in page.get_text("dict", sort=True)["blocks"]:
                if block.get("type") != 0:
                    continue
                for line in block["lines"]:
                    spans = [sp for sp in line["spans"] if sp["text"].strip()]
                    if not spans:
                        continue
                    text = normalize_text(" ".join(sp["text"].strip() for sp in spans))
                    if not text:
                        continue
                    bold = all("Bold" in sp["font"] or sp["flags"] & 16 for sp in spans)
                    lines.append((pno, text, max(sp["size"] for sp in spans), bool(bold)))
    if not lines:
        return []
    weight: dict[float, int] = {}
    for _, text, size, _ in lines:
        weight[round(size, 1)] = weight.get(round(size, 1), 0) + len(text)
    body = max(weight, key=weight.get)
    drop = {h.lower() for h in drop_headings}
    sections: list[dict] = []
    heading: str | None = None
    page: int | None = None
    buf: list[str] = []

    def flush() -> None:
        text = "\n".join(buf).strip()
        if text and (heading or "").lower() not in drop:
            sections.append({"heading": heading, "text": text, "page": page})

    for pno, text, size, bold in lines:
        compact = text.replace(" ", "")
        letters = sum(c.isalpha() for c in compact)
        is_heading = (
            3 <= len(text) <= max_heading
            and letters >= 0.6 * len(compact)
            and not text.endswith((",", ";"))
            and (
                size >= body * 1.18
                or (bold and (text.isupper() or size >= body * 1.05))
                or (text.isupper() and len(text) >= 6 and size >= body)
            )
        )
        if is_heading:
            label = text.strip(" :•-")
            if buf:
                flush()
                buf, heading = [], label
            elif heading and page == pno and len(heading) < 60:
                heading = f"{heading} {label}"  # a heading printed over two lines
            else:
                heading = label
            page = pno
            continue
        if page is None:
            page = pno
        buf.append(text)
    flush()
    return sections


# ------------------------------------------------------------------ HTML extraction
_SKIP_TAGS = {
    "script",
    "style",
    "noscript",
    "nav",
    "header",
    "footer",
    "aside",
    "form",
    "button",
    "svg",
    "iframe",
    "template",
    "select",
    "figure",
}
_SKIP_CLASS = re.compile(
    r"breadcrumb|share|social|footer|navbar|nav-|menu|related|banner|alert-|cookie|skip|"
    r"page-tools|last-reviewed|toolkit|subscribe|feedback|header|sidebar|toc\b|table-of-contents|"
    # citation markers glued to numbers ("by 2050.<a>1</a>") would corrupt numeric claim checks
    r"references-cite|cite__link|footnote-ref|fn-ref|xref-bibr",
    re.I,
)
_BLOCK = {
    "p",
    "li",
    "dd",
    "dt",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "td",
    "th",
    "tr",
    "div",
    "section",
    "br",
    "blockquote",
    "summary",
    "caption",
}
_HEADING = {"h1": 1, "h2": 2, "h3": 3, "h4": 4}


class _Extractor(HTMLParser):
    """Collects (heading, text) sections from the first element that matches the root hint."""

    def __init__(self, root_tag: str, root_attr: str | None) -> None:
        super().__init__(convert_charrefs=True)
        self.root_tag, self.root_attr = root_tag, root_attr
        self.depth = 0  # >0 while inside the root element
        self.skip = 0
        self.stack: list[tuple[str, bool]] = []
        self.sections: list[tuple[str | None, list[str]]] = [(None, [])]
        self.buf: list[str] = []
        self.heading_buf: list[str] | None = None
        self.done = False
        self.title_parts: list[str] = []
        self._in_title = False

    def _flush(self) -> None:
        text = " ".join("".join(self.buf).split())
        if text:
            self.sections[-1][1].append(text)
        self.buf = []

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        if self.done:
            return
        a = dict(attrs)
        if self.depth == 0:
            if tag == self.root_tag and (
                self.root_attr is None
                or self.root_attr in (a.get("id") or "")
                or self.root_attr in (a.get("class") or "")
            ):
                self.depth = 1
                self.stack = [(tag, False)]
            return
        skipping = (
            tag in _SKIP_TAGS
            or bool(_SKIP_CLASS.search(f"{a.get('class') or ''} {a.get('id') or ''}"))
            or (a.get("aria-hidden") == "true" or "hidden" in a)
        )
        if tag in ("br", "img", "hr", "input", "meta", "link", "source", "wbr"):
            if tag == "br":
                self.buf.append(" ")
            return
        self.stack.append((tag, skipping))
        if skipping:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in _HEADING:
            self._flush()
            self.heading_buf = []
        elif tag in _BLOCK:
            self._flush()
        if tag in ("td", "th"):
            self.buf.append(" | ")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if self.done or self.depth == 0:
            return
        # pop to the matching tag (HTML is often not well formed)
        idx = next((i for i in range(len(self.stack) - 1, -1, -1) if self.stack[i][0] == tag), None)
        if idx is None:
            return
        for t, skipping in reversed(self.stack[idx:]):
            if skipping:
                self.skip -= 1
            if not self.skip and t in _HEADING and self.heading_buf is not None:
                heading = " ".join("".join(self.heading_buf).split())
                self.heading_buf = None
                if heading:
                    self.sections.append((heading, []))
            elif not self.skip and t in _BLOCK:
                self._flush()
        self.stack = self.stack[:idx]
        if not self.stack:
            self._flush()
            self.done = True

    def handle_data(self, data):
        if self._in_title:
            self.title_parts.append(data)
        if self.done or self.depth == 0 or self.skip:
            return
        if self.heading_buf is not None:
            self.heading_buf.append(data)
        else:
            self.buf.append(data)


@dataclass
class ExtractedPage:
    title: str
    sections: list[dict]  # [{"heading": str|None, "text": str}]
    flagged: list[str]  # headings of sections that look like instructions to a model


def extract_html(
    data: bytes, root: tuple[str, str | None] = ("main", None), *, drop_headings: tuple[str, ...] = ()
) -> ExtractedPage:
    text = data.decode("utf-8", errors="replace")
    p = _Extractor(*root)
    try:
        p.feed(text)
        p.close()
    except Exception as exc:  # noqa: BLE001 - malformed markup is a parse failure, never a crash
        raise AcquisitionError("parse_failed", f"HTML could not be parsed ({type(exc).__name__}).") from exc
    if p.depth == 0:
        raise AcquisitionError("root_not_found", f"No <{root[0]}> content root was found.")
    sections, flagged = [], []
    drop = tuple(d.lower() for d in drop_headings)
    for heading, parts in p.sections:
        if heading and heading.lower().startswith(drop):
            continue
        body = normalize_text("\n".join(parts))
        if not body:
            continue
        if INSTRUCTION_PATTERNS.search(body):
            flagged.append(heading or "(untitled)")
        sections.append({"heading": heading, "text": body})
    title = " ".join(html.unescape("".join(p.title_parts)).split())
    return ExtractedPage(title, sections, flagged)


def corpus_document(source: dict, page_sections: list[dict], fetched: Fetched | None, *, retrieved: str) -> dict:
    """The JSON corpus document written to knowledge/corpus/... and later ingested by `load_document`."""
    meta = {
        "doc_key": source["doc_key"],
        "title": source["title"],
        "organization": source["organization"],
        "source_url": source["url"],
        "publication_date": source.get("publication_date"),
        "guideline_version": source.get("guideline_version"),
        "license": source["license"],
        "category": source["category"],
        "extra": {
            "source_id": source["source_id"],
            "topics": source.get("topics", []),
            "population": source.get("population", ["general"]),
            "geography": source.get("geography", ["global"]),
            "content_kind": source.get("content_kind", "verbatim_public_domain"),
            "retrieval_date": retrieved,
            "source_sha256": fetched.checksum if fetched else None,
            "final_url": fetched.url if fetched else None,
        },
    }
    # Phase 18 fields are written only when set, so earlier corpus files stay byte-identical.
    for key in ("audience", "permission_basis", "guideline_series", "supersedes", "condition_scope"):
        if source.get(key):
            meta["extra"][key] = source[key]
    return {"metadata": meta, "sections": page_sections}


def canonical_json(doc: dict) -> bytes:
    return (json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode()
