"""
Medical knowledge corpus (PR 8): source manifests, controlled acquisition and the evidence register.

Layout (repository root):
  knowledge/manifests/<area>_sources.json  reviewed source records (the evidence register input)
  knowledge/manifests/acquisition_log.json  what acquisition actually did, per source (status, checksums, dates)
  knowledge/corpus/<category>/<name>.json   acquired, permitted content as ingestible JSON documents

Workflow (nothing here approves anything):
  manifest record -> acquire (allowlisted fetch, licence rules, extraction, injection screen)
  -> corpus JSON (provenance + SHA-256) -> ingest as pending_review -> clinician review -> approved index

Acquisition methods
  medlineplus_topic  MedlinePlus health-topic summary via the official NLM web service (public domain)
  html_page          a single allowlisted public-domain page (MedlinePlus medical tests, CDC, NCI)
  pmc_oa             full text of a PubMed Central Open Access article, only when its licence code permits reuse
  who_summary        an ORIGINAL summary written for this project from a WHO page (WHO text is not stored);
                     every number in the summary must occur in the page fetched at acquisition time
  pubmed_metadata    bibliographic record only (title, journal, date, identifiers); no abstract or text is stored
  pdf_document       (Phase 18) one allowlisted PDF whose publisher's terms permit reproduction (Indian government
                     ICMR/NHM documents) or that is public domain; text is split at the document's printed headings

Licensing policy (docs/research/EVIDENCE_REGISTER.md):
  full text is stored only for US federal public-domain works (NLM/MedlinePlus, CDC, NCI) and CC BY articles;
  CC BY-NC*, CC BY-ND*, "TDM" author manuscripts and unknown licences are metadata-only.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .acquisition import (
    PDF_MAX_BYTES,
    PDF_RECORD_MAX_BYTES_CEILING,
    AcquisitionError,
    canonical_json,
    corpus_document,
    extract_html,
    fetch,
    pdf_heading_sections,
)
from .documents import INSTRUCTION_PATTERNS, normalize_text

ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_ROOT = ROOT / "knowledge"
MANIFEST_DIR = KNOWLEDGE_ROOT / "manifests"
CORPUS_DIR = KNOWLEDGE_ROOT / "corpus"
LOG_PATH = MANIFEST_DIR / "acquisition_log.json"

CATEGORIES = (
    "ncd",
    "cardiovascular",
    "cardiac_arrest",
    "hypertension",
    "diabetes",
    "dyslipidemia",
    "cancer",
    "respiratory",
    "kidney_health",
    "liver_health",
    "neurological",
    "endocrine",
    "mental_health",
    "musculoskeletal",
    "autoimmune",
    "nutrition",
    "lifestyle",
    "biomarkers",
    "indian_guidelines",
    "risk_models",
    "population_health",
)
POPULATIONS = ("general", "adults", "children", "older_adults", "pregnancy", "women", "men")
METHODS = ("medlineplus_topic", "html_page", "pmc_oa", "who_summary", "pubmed_metadata", "blocked", "pdf_document")
LICENSING = (
    "public_domain",
    "cc_by",
    "summary_only",
    "metadata_only",
    "blocked_licence",
    "blocked_access",
    "reuse_permitted",  # Phase 18: publisher terms permit reproduction with acknowledgement (permission_basis)
)
AUDIENCES = ("patient", "clinician", "public_health", "research")
REUSABLE_PMC_LICENCES = {"CC BY", "CC0"}
# Imported files may never carry review or approval identity: only the clinician review endpoint sets it.
FORBIDDEN_MANIFEST_KEYS = {
    "review_status",
    "reviewer",
    "reviewer_name",
    "reviewer_user_id",
    "reviewed_at",
    "approved",
    "approved_by",
    "approval",
    "approval_date",
    "approver",
}
_SLUG = re.compile(r"^[a-z0-9][a-z0-9_]*$")
_KEY = re.compile(r"^[a-z0-9][a-z0-9._/-]{1,118}[a-z0-9]$")


class CorpusError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message


class SummarySection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    heading: str = Field(min_length=2, max_length=200)
    text: str = Field(min_length=20, max_length=4000)


class SourceRecord(BaseModel):
    """One evidence-register entry. Fields follow PR 8 section 10; unknown values stay null, never guessed."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_id: str = Field(min_length=3, max_length=80)
    doc_key: str | None = Field(default=None, max_length=120)
    method: Literal[
        "medlineplus_topic", "html_page", "pmc_oa", "who_summary", "pubmed_metadata", "blocked", "pdf_document"
    ]
    title: str = Field(min_length=3, max_length=300)
    organization: str = Field(min_length=2, max_length=120)
    authors: list[str] = Field(default_factory=list, max_length=12)
    journal: str | None = Field(default=None, max_length=200)
    url: str | None = Field(default=None, max_length=500)
    doi: str | None = Field(default=None, max_length=120)
    pmid: str | None = Field(default=None, pattern=r"^\d{1,9}$")
    pmcid: str | None = Field(default=None, pattern=r"^PMC\d{1,9}$")
    publication_date: str | None = Field(default=None, pattern=r"^\d{4}(-\d{2}(-\d{2})?)?$")
    guideline_version: str | None = Field(default=None, max_length=64)
    category: str
    topics: list[str] = Field(default_factory=list, max_length=12)
    population: list[str] = Field(default_factory=lambda: ["general"], min_length=1)
    geography: list[str] = Field(default_factory=lambda: ["global"], min_length=1)
    country: str | None = Field(default=None, max_length=60)  # publisher's country
    study_type: str = Field(max_length=80)
    evidence_grade: str | None = Field(default=None, max_length=80)  # only when the source itself reports one
    clinical_applicability: str | None = Field(default=None, max_length=600)
    limitations: list[str] = Field(default_factory=list, max_length=10)
    copyright_status: str = Field(max_length=200)
    licensing_status: Literal[
        "public_domain", "cc_by", "summary_only", "metadata_only", "blocked_licence", "blocked_access",
        "reuse_permitted",
    ]
    license: str = Field(max_length=120)  # the short licence string stored on the registry document
    root: list[str | None] | None = None  # html_page: [tag, id-or-class substring]
    drop_headings: list[str] = Field(default_factory=list, max_length=20)
    # PR 8B: heading for untitled lead text on multi-page topics (e.g. NHLBI "Treatment" subpages), taken from the
    # page's own title so that coverage profiles can see what the lead text is about. Never invented content.
    lead_heading: str | None = Field(default=None, max_length=120)
    summary_sections: list[SummarySection] = Field(default_factory=list, max_length=12)
    blocked_reason: str | None = Field(default=None, max_length=300)
    # Phase 18 (optional; omitted from corpus files when unset)
    audience: Literal["patient", "clinician", "public_health", "research"] | None = None
    permission_basis: str | None = Field(default=None, max_length=400)  # terms page URL + the reuse wording relied on
    guideline_series: str | None = Field(default=None, max_length=80)  # e.g. "icmr_stw_hypertension"
    supersedes: list[str] = Field(default_factory=list, max_length=6)  # source_ids this record replaces
    # "section": a multi-condition document (e.g. a national NCD manual); a section counts towards a condition's
    # coverage only if it names that condition (profiles.py), so one manual cannot fill every condition's grid.
    condition_scope: Literal["document", "section"] | None = None
    # Phase 18B bounded exception for one large official PDF: a byte cap above PDF_MAX_BYTES (never above
    # PDF_RECORD_MAX_BYTES_CEILING) that is only accepted together with the page range to read.
    pdf_max_bytes: int | None = Field(default=None, gt=0)
    pdf_pages: list[int] | None = Field(default=None, min_length=2, max_length=2)
    pdf_exception_reason: str | None = Field(default=None, max_length=300)

    @model_validator(mode="before")
    @classmethod
    def _no_approval_identity(cls, data):
        if isinstance(data, dict):
            bad = sorted(FORBIDDEN_MANIFEST_KEYS & set(data))
            if bad:
                raise ValueError(f"manifests cannot set review or approval fields: {', '.join(bad)}")
        return data

    @field_validator("source_id")
    @classmethod
    def _sid(cls, v):
        if not _SLUG.match(v):
            raise ValueError("source_id must be a lowercase slug")
        return v

    @field_validator("doc_key")
    @classmethod
    def _key(cls, v):
        if v is not None and not _KEY.match(v):
            raise ValueError("invalid doc_key")
        return v

    @field_validator("category")
    @classmethod
    def _cat(cls, v):
        if v not in CATEGORIES:
            raise ValueError(f"unknown category {v}")
        return v

    @field_validator("population")
    @classmethod
    def _pop(cls, v):
        bad = [p for p in v if p not in POPULATIONS]
        if bad:
            raise ValueError(f"unknown population {bad}")
        return v

    @field_validator("topics")
    @classmethod
    def _topics(cls, v):
        if not all(_SLUG.match(t) for t in v):
            raise ValueError("topics must be lowercase slugs")
        return v

    @field_validator("url")
    @classmethod
    def _url(cls, v):
        if v and not v.startswith("https://"):
            raise ValueError("source URLs must be https")
        return v

    @model_validator(mode="after")
    def _consistent(self):
        stores_text = self.method in ("medlineplus_topic", "html_page", "pmc_oa", "who_summary", "pdf_document")
        if stores_text and not (self.doc_key and self.url):
            raise ValueError("acquired sources need doc_key and url")
        if self.method == "pmc_oa" and not self.pmcid:
            raise ValueError("pmc_oa sources need a pmcid")
        if self.method == "who_summary" and not self.summary_sections:
            raise ValueError("who_summary sources need summary_sections")
        if self.method in ("pubmed_metadata", "blocked") and self.doc_key:
            raise ValueError("metadata-only and blocked sources are not ingested, so they have no doc_key")
        if self.method == "blocked" and not self.blocked_reason:
            raise ValueError("blocked sources need a blocked_reason")
        expected = {
            "medlineplus_topic": {"public_domain"},
            "html_page": {"public_domain"},
            "pmc_oa": {"cc_by"},
            "who_summary": {"summary_only"},
            "pubmed_metadata": {"metadata_only", "blocked_licence"},
            "blocked": {"blocked_access", "blocked_licence"},
            "pdf_document": {"public_domain", "reuse_permitted"},
        }[self.method]
        if self.licensing_status not in expected:
            raise ValueError(f"{self.method} sources must have licensing_status in {sorted(expected)}")
        if self.licensing_status == "reuse_permitted" and not self.permission_basis:
            raise ValueError("reuse_permitted sources must record the permission_basis they rely on")
        if self.pdf_max_bytes is not None or self.pdf_pages is not None:
            if self.method != "pdf_document":
                raise ValueError("pdf_max_bytes / pdf_pages apply only to pdf_document sources")
            if self.pdf_max_bytes is not None and (self.pdf_max_bytes > PDF_RECORD_MAX_BYTES_CEILING
                                                   or not self.pdf_pages or not self.pdf_exception_reason):
                raise ValueError("a per-record PDF byte cap needs a page range and a reason, and may not exceed "
                                 "PDF_RECORD_MAX_BYTES_CEILING")
            if self.pdf_pages and not 1 <= self.pdf_pages[0] <= self.pdf_pages[1]:
                raise ValueError("pdf_pages must be [first, last] with 1 <= first <= last")
        if self.source_id in self.supersedes:
            raise ValueError("a source cannot supersede itself")
        return self

    @property
    def content_kind(self) -> str:
        if self.licensing_status == "reuse_permitted":
            return "verbatim_permitted_reuse"
        return {"who_summary": "original_summary", "pmc_oa": "open_access_full_text"}.get(
            self.method, "verbatim_public_domain"
        )


def parse_manifest(data: dict, name: str = "manifest") -> list[SourceRecord]:
    if not isinstance(data, dict) or not isinstance(data.get("sources"), list):
        raise CorpusError("invalid_manifest", f'{name}: expected {{"sources": [...]}}')
    out = []
    for i, raw in enumerate(data["sources"]):
        try:
            out.append(SourceRecord.model_validate(raw))
        except ValidationError as exc:
            msgs = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'record'}: {e['msg']}" for e in exc.errors()[:4])
            raise CorpusError("invalid_source", f"{name} source #{i + 1}: {msgs}") from exc
    return out


def load_manifests(directory: Path = MANIFEST_DIR) -> list[SourceRecord]:
    records: list[SourceRecord] = []
    for path in sorted(directory.glob("*_sources.json")):
        records.extend(parse_manifest(json.loads(path.read_text()), path.name))
    seen_ids, seen_keys = set(), set()
    for r in records:
        if r.source_id in seen_ids:
            raise CorpusError("duplicate_source", f"duplicate source_id {r.source_id}")
        seen_ids.add(r.source_id)
        if r.doc_key:
            if r.doc_key in seen_keys:
                raise CorpusError("duplicate_doc_key", f"duplicate doc_key {r.doc_key}")
            seen_keys.add(r.doc_key)
    urls = [r.url for r in records if r.url and r.method != "pubmed_metadata"]
    dup = {u for u in urls if urls.count(u) > 1}
    if dup:
        raise CorpusError("duplicate_url", f"the same URL is listed twice: {sorted(dup)[0]}")
    return records


def corpus_path(rec: SourceRecord, base: Path = CORPUS_DIR) -> Path:
    name = re.sub(r"[^a-z0-9]+", "-", rec.doc_key.split("/", 1)[-1].lower()).strip("-")[:90]
    return base / rec.category / f"{rec.source_id}--{name}.json"


# ------------------------------------------------------------------ extraction per method
_NUM = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*")


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in _NUM.findall(text)}


def _page_date(text: str) -> str | None:
    """A 'last reviewed/updated' date printed on the page, as YYYY-MM-DD, if one is present."""
    months = {
        m: i
        for i, m in enumerate(
            (
                "january",
                "february",
                "march",
                "april",
                "may",
                "june",
                "july",
                "august",
                "september",
                "october",
                "november",
                "december",
            ),
            start=1,
        )
    }
    for pat in (
        r"(?:last (?:updated|reviewed)|page last reviewed|reviewed|updated)\s*:?\s*"
        r"([A-Z][a-z]+)\.? (\d{1,2}),? (\d{4})",
        r"^For Everyone ([A-Z][a-z]+) (\d{1,2}), (\d{4})",
    ):
        m = re.search(pat, text, re.I | re.M)
        month = next((i for name, i in months.items() if m and name.startswith(m.group(1).lower()[:3])), None)
        if m and month and len(m.group(1)) >= 3:
            return f"{int(m.group(3)):04d}-{month:02d}-{int(m.group(2)):02d}"
    return None


def _medlineplus_topic(rec: SourceRecord) -> tuple[list[dict], object, dict]:
    import html as _html
    import urllib.parse

    term = urllib.parse.quote(f'title:"{rec.title}"')
    f = fetch(f"https://wsearch.nlm.nih.gov/ws/query?db=healthTopics&term={term}&retmax=8", expect="xml")
    xml = f.data.decode("utf-8", "replace")
    for url, body in re.findall(r'<document rank="\d+" url="([^"]+)">(.*?)</document>', xml, re.S):
        if url != rec.url:
            continue
        summary = re.search(r'<content name="FullSummary">(.*?)</content>', body, re.S)
        org = re.search(r'<content name="organizationName">(.*?)</content>', body, re.S)
        if not summary:
            break
        raw = _html.unescape(summary.group(1))
        raw = re.sub(r"</?span[^>]*>", "", raw)
        # The summary uses plain-text question headings followed by paragraphs; make them headings.
        # A heading starts with a capitalised word and has no digits glued to letters, so a question that follows a
        # flattened table ("...40mg/dLWhat else can affect my HDL level?") is cut off cleanly from the table text.
        raw = re.sub(r"([A-Z][a-z](?:[^<>?\d]| \d+ ){1,158}\?)\s*(?=<(p|ul|ol)>)", r"<h2>\1</h2>", raw)
        # The web service strips table markup, leaving cells run together ("Normal Less than 120and Less than 80
        # Elevated120 - 129..."). Such bare runs with numbers are unreadable and could be mis-cited: drop them.
        raw, tables_removed = re.subn(r"(</p>|</ul>|</ol>|</h2>)([^<]*\d[^<]*)(?=<|$)", r"\1", raw)
        page = extract_html(f"<main>{raw}</main>".encode(), ("main", None))
        return (
            page.sections,
            f,
            {
                "publisher": org.group(1).strip() if org else None,
                "flagged": page.flagged,
                "tables_removed": tables_removed,
            },
        )
    raise AcquisitionError("not_found", "The health topic was not returned by the MedlinePlus web service.")


def _html_page(rec: SourceRecord) -> tuple[list[dict], object, dict]:
    f = fetch(rec.url, expect="html")
    raw = f.data.decode("utf-8", "replace")
    root = tuple(rec.root) if rec.root else ("main", None)
    page = extract_html(f.data, root, drop_headings=tuple(rec.drop_headings))
    body = "\n".join(s["text"] for s in page.sections)
    if "A.D.A.M." in body or "adam.com" in body.lower():
        raise AcquisitionError("licensed_content", "The page contains licensed (A.D.A.M.) content; not reusable.")
    sections = page.sections
    if rec.lead_heading and sections and sections[0]["heading"] is None:
        sections = [{**sections[0], "heading": rec.lead_heading}] + sections[1:]
    # CDC pages start with an audience/date banner ("For Everyone May 15, 2024"): keep the date, drop the banner.
    meta = re.search(r'<meta property="cdc:last_updated" content="([A-Z][a-z]+\.? \d{1,2}, \d{4})"', raw)
    page_date = _page_date(f"Last updated {meta.group(1)}") if meta else _page_date(body)
    if not page_date:  # PR 8B: NHLBI <time datetime>, NIDDK "Last Reviewed Month YYYY", MedlinePlus Genetics
        t = re.search(r'Last updated on\s*<time datetime="(\d{4}-\d{2}-\d{2})', raw)
        if t:
            page_date = t.group(1)
        else:
            plain = re.sub(r"<[^>]+>", " ", raw)
            page_date = _page_date(" ".join(plain.split()))
            m = None if page_date else re.search(r"Last [Rr]eviewed\s+([A-Z][a-z]+) (\d{4})", plain)
            if m:
                mon = _page_date(f"Last reviewed {m.group(1)} 1, {m.group(2)}")
                page_date = mon[:7] if mon else None
    if sections and re.match(r"^(For Everyone|Health Care Providers|Public Health)\b", sections[0]["text"]):
        lines = sections[0]["text"].split("\n")
        rest = "\n".join(lines[1:]).strip()
        sections = ([{**sections[0], "text": rest}] if rest else []) + sections[1:]
    if sections:  # a bare "May 14, 2024" date line printed before the lead paragraph
        lead = re.sub(r"^[A-Z][a-z]{2,8}\.? \d{1,2}, \d{4}(\s+|$)", "", sections[0]["text"]).strip()
        sections = ([{**sections[0], "text": lead}] if lead else []) + sections[1:]
    return (
        sections,
        f,
        {
            "page_date": page_date,
            "flagged": page.flagged,
            "html_title": page.title,
            "raw_has_title": rec.title.split(":")[0].lower() in raw.lower(),
        },
    )


def _jats_sections(xml: str) -> list[dict]:
    """Body sections of a JATS article (titles and paragraphs). References, figures' images and back matter dropped."""
    import xml.etree.ElementTree as ET

    if re.search(r"<!ENTITY", xml, re.I):
        raise AcquisitionError("unsafe_xml", "XML entity declarations are refused.")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise AcquisitionError("parse_failed", "The article XML could not be parsed.") from exc

    def flat(el) -> list[str]:
        if el.tag == "xref" and el.get("ref-type") in ("bibr", "fn", "table-fn"):
            return [" ", el.tail or ""]  # citation markers glued to numbers ("2030.1") would corrupt numeric checks
        out = [el.text or ""]
        for child in el:
            out += flat(child)
        if el.tag in ("td", "th"):
            out.append(" | ")
        elif el.tag == "tr":
            out.append("\n")
        out.append(el.tail or "")
        return out

    def text(el) -> str:
        parts = flat(el)
        parts[-1] = ""  # an element's own tail belongs to its parent
        return " ".join("".join(parts).split())

    sections: list[dict] = []
    abstract = root.find(".//front//abstract")
    if abstract is not None:
        parts = []
        for sec in abstract.findall(".//sec") or [abstract]:
            title = sec.find("title")
            paras = [text(p) for p in sec.findall("p")]
            parts.append(((text(title) + ": ") if title is not None else "") + " ".join(paras))
        sections.append({"heading": "Abstract", "text": normalize_text("\n".join(p for p in parts if p.strip()))})
    body = root.find(".//body")
    if body is not None:

        def walk(sec, trail):
            title = sec.find("title")
            heading = " / ".join(trail + ([text(title)] if title is not None else []))[:290] or None
            paras = [text(p) for p in sec.findall("p")]
            for tw in sec.findall("table-wrap"):
                cap = tw.find(".//caption")
                rows = [text(tr).strip(" |") for tr in tw.findall(".//tr")]
                paras.append(((text(cap) + "\n") if cap is not None else "") + "\n".join(rows[:40]))
            if paras:
                sections.append({"heading": heading, "text": normalize_text("\n".join(paras))})
            for child in sec.findall("sec"):
                walk(child, trail + ([text(title)] if title is not None else []))

        for p in body.findall("p"):
            sections.append({"heading": None, "text": normalize_text(text(p))})
        for sec in body.findall("sec"):
            walk(sec, [])
    return [s for s in sections if s["text"]]


def _pmc_oa(rec: SourceRecord) -> tuple[list[dict], object, dict]:
    base = "https://pmc-oa-opendata.s3.amazonaws.com/"
    listing = fetch(f"{base}?list-type=2&prefix={rec.pmcid}.&max-keys=100", expect="xml").data.decode()
    keys = re.findall(r"<Key>([^<]+)</Key>", listing)
    metas = sorted((k for k in keys if k.endswith(".json")), key=lambda k: int(k.split(".")[1].split("/")[0]))
    if not metas:
        raise AcquisitionError("not_open_access", "The article is not in the PMC Open Access subset.")
    meta = json.loads(fetch(base + metas[-1], expect="object").data)
    licence = meta.get("license_code")
    if licence not in REUSABLE_PMC_LICENCES or not meta.get("is_pmc_openaccess") or meta.get("is_retracted"):
        raise AcquisitionError("licence_not_reusable", f"PMC licence '{licence}' does not permit storing the text.")
    if str(meta.get("pmid")) != rec.pmid:
        raise AcquisitionError("identifier_mismatch", "The PMC record's PMID differs from the manifest.")
    xml_key = metas[-1].replace(".json", ".xml")
    if xml_key not in keys:
        raise AcquisitionError("not_found", "No article XML in the Open Access record.")
    f = fetch(base + xml_key, expect="object")
    sections = _jats_sections(f.data.decode("utf-8", "replace"))
    return (
        sections,
        f,
        {"pmc_license": licence, "pmc_citation": meta.get("citation"), "pmc_version": meta.get("version")},
    )


def _who_summary(rec: SourceRecord) -> tuple[list[dict], object, dict]:
    f = fetch(rec.url, expect="html")
    page = extract_html(f.data, ("article", None))
    source_text = "\n".join(s["text"] for s in page.sections)
    source_numbers = numbers(source_text)
    for sec in rec.summary_sections:
        missing = numbers(sec.text) - source_numbers
        if missing:
            raise AcquisitionError(
                "summary_not_supported", f"Summary numbers not found in the fetched page: {sorted(missing)[:5]}"
            )
    sections = [{"heading": s.heading, "text": normalize_text(s.text)} for s in rec.summary_sections]
    return sections, f, {"page_date": _page_date(source_text), "summary_numbers_verified": True}


def _pdf_document(rec: SourceRecord) -> tuple[list[dict], object, dict]:
    f = fetch(rec.url, expect="pdf", max_bytes=rec.pdf_max_bytes or PDF_MAX_BYTES)
    rng = tuple(rec.pdf_pages) if rec.pdf_pages else None
    sections = pdf_heading_sections(f.data, drop_headings=tuple(rec.drop_headings), page_range=rng)
    pages = max((s["page"] or 0 for s in sections), default=0)
    if rec.lead_heading and sections and sections[0]["heading"] is None:
        sections = [{**sections[0], "heading": rec.lead_heading}] + sections[1:]
    info = {"pdf_pages": pages}
    if rec.pdf_max_bytes:
        info["bounded_exception"] = {"max_bytes": rec.pdf_max_bytes, "pages": list(rec.pdf_pages or []),
                                     "bytes": len(f.data)}
    return sections, f, info


_METHODS = {
    "pdf_document": _pdf_document,
    "medlineplus_topic": _medlineplus_topic,
    "html_page": _html_page,
    "pmc_oa": _pmc_oa,
    "who_summary": _who_summary,
}


@dataclass
class AcquireResult:
    source_id: str
    status: str  # acquired | unchanged | failed | metadata_only | blocked
    detail: dict


def acquire(
    records: list[SourceRecord],
    *,
    base: Path = CORPUS_DIR,
    log_path: Path = LOG_PATH,
    only: set[str] | None = None,
    delay: float = 0.6,
    today: str | None = None,
) -> list[AcquireResult]:
    """Fetch permitted content for each record and write corpus JSON. Failures are logged, never fatal."""
    today = today or date.today().isoformat()
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    results = []
    for rec in records:
        if only and rec.source_id not in only:
            continue
        if rec.method in ("pubmed_metadata", "blocked"):
            status = "metadata_only" if rec.method == "pubmed_metadata" else "blocked"
            entry = {"status": status, "licensing_status": rec.licensing_status, "reason": rec.blocked_reason}
            log[rec.source_id] = {**log.get(rec.source_id, {}), **entry}
            results.append(AcquireResult(rec.source_id, status, entry))
            continue
        try:
            sections, fetched, info = _METHODS[rec.method](rec)
            flagged = [s.get("heading") or "(untitled)" for s in sections if INSTRUCTION_PATTERNS.search(s["text"])]
            if sum(len(s["text"]) for s in sections) < 200:
                raise AcquisitionError("too_little_text", "Less than 200 characters of content were extracted.")
            path = corpus_path(rec, base)
            source = {
                "source_id": rec.source_id,
                "doc_key": rec.doc_key,
                "title": rec.title,
                "organization": rec.organization,
                "url": rec.url,
                "publication_date": rec.publication_date or info.get("page_date"),
                "guideline_version": rec.guideline_version,
                "license": rec.license,
                "category": rec.category,
                "topics": rec.topics,
                "population": rec.population,
                "geography": rec.geography,
                "content_kind": rec.content_kind,
                "audience": rec.audience,
                "permission_basis": rec.permission_basis,
                "guideline_series": rec.guideline_series,
                "supersedes": rec.supersedes,
                "condition_scope": rec.condition_scope,
            }
            prev = log.get(rec.source_id, {})
            doc = corpus_document(source, sections, fetched, retrieved=prev.get("retrieval_date", today))
            doc["metadata"]["extra"]["flagged_sections"] = flagged
            blob = canonical_json(doc)
            status = "unchanged"
            if not path.exists() or path.read_bytes() != blob:
                if path.exists():  # content changed upstream: new retrieval date, new version on ingest
                    doc["metadata"]["extra"]["retrieval_date"] = today
                    blob = canonical_json(doc)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(blob)
                status = "acquired"
            entry = {
                "status": "acquired",
                "retrieval_date": doc["metadata"]["extra"]["retrieval_date"],
                "source_sha256": fetched.checksum,
                "corpus_sha256": hashlib.sha256(blob).hexdigest(),
                "corpus_path": str(path.relative_to(base.parent.parent))
                if base.parent.parent in path.parents
                else str(path),
                "final_url": fetched.url,
                "sections": len(sections),
                "chars": sum(len(s["text"]) for s in sections),
                "flagged_sections": flagged,
                "licensing_status": rec.licensing_status,
                **{
                    k: v
                    for k, v in info.items()
                    if k
                    in (
                        "page_date",
                        "pmc_license",
                        "pmc_version",
                        "publisher",
                        "summary_numbers_verified",
                        "tables_removed",
                        "pdf_pages",
                    )
                },
            }
            if prev.get("source_sha256") and prev["source_sha256"] != fetched.checksum:
                entry["previous_source_sha256"] = prev["source_sha256"]
            log[rec.source_id] = entry
            results.append(AcquireResult(rec.source_id, status, entry))
        except AcquisitionError as exc:
            entry = {
                "status": "failed",
                "error_code": exc.code,
                "error": exc.message,
                "attempted": today,
                "licensing_status": rec.licensing_status,
            }
            log[rec.source_id] = {**{k: v for k, v in log.get(rec.source_id, {}).items() if k != "status"}, **entry}
            results.append(AcquireResult(rec.source_id, "failed", entry))
        if delay:
            time.sleep(delay)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(dict(sorted(log.items())), indent=1, ensure_ascii=False) + "\n")
    return results


def corpus_files(base: Path = CORPUS_DIR) -> list[Path]:
    return sorted(base.glob("*/*.json"))


def verify_corpus(records: list[SourceRecord], *, base: Path = CORPUS_DIR, log_path: Path = LOG_PATH) -> dict:
    """Offline integrity check: every acquired source has its corpus file, with the logged checksum and the
    manifest's identity and licence; no orphan files; no file carries review or approval fields."""
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    problems: list[dict] = []
    expected = set()
    for rec in records:
        if not rec.doc_key:
            continue
        path = corpus_path(rec, base)
        expected.add(path.resolve())
        entry = log.get(rec.source_id, {})
        if entry.get("status") != "acquired":
            problems.append({"source_id": rec.source_id, "problem": f"not acquired ({entry.get('status', 'never')})"})
            continue
        if not path.exists():
            problems.append({"source_id": rec.source_id, "problem": "corpus file missing"})
            continue
        blob = path.read_bytes()
        if hashlib.sha256(blob).hexdigest() != entry.get("corpus_sha256"):
            problems.append({"source_id": rec.source_id, "problem": "checksum differs from the acquisition log"})
        meta = json.loads(blob).get("metadata", {})
        if (
            meta.get("doc_key") != rec.doc_key
            or meta.get("license") != rec.license
            or meta.get("source_url") != rec.url
        ):
            problems.append({"source_id": rec.source_id, "problem": "corpus metadata differs from the manifest"})
        if FORBIDDEN_MANIFEST_KEYS & (set(meta) | set(meta.get("extra") or {})):
            problems.append({"source_id": rec.source_id, "problem": "corpus file carries review/approval fields"})
    orphans = [str(p) for p in corpus_files(base) if p.resolve() not in expected]
    problems += [{"source_id": None, "problem": f"orphan corpus file {p}"} for p in orphans]
    return {"records": len(records), "acquirable": len(expected), "problems": problems}
