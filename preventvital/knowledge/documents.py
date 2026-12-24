"""
Document loading, metadata validation, text normalisation and chunking.

Supported formats: PDF (per-page text via PyMuPDF), TXT, Markdown (optional
front matter, sections by heading) and JSON (a generic section schema; the
MediBot knowledge base has its own importer in importers.py).

Nothing here judges medical correctness. Metadata records where text came from
and its clinical review state; every new document starts as `pending_review`.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

FORMATS = {".pdf": "pdf", ".txt": "txt", ".md": "markdown", ".markdown": "markdown", ".json": "json"}
# Organisations whose material PR 3 prioritises. Others are accepted but recorded as such.
PRIORITY_ORGANIZATIONS = ("ICMR", "WHO", "CDC", "NHS", "MedlinePlus", "RSSDI")
_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9._/-]{1,118}[a-z0-9]$")


class DocumentError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message


class DocumentMetadata(BaseModel):
    """Provenance supplied by whoever ingests the document (sidecar JSON, front matter or API form)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    doc_key: str | None = Field(default=None, max_length=120)
    title: str = Field(min_length=3, max_length=300)
    organization: str = Field(min_length=2, max_length=120)
    source_url: str | None = Field(default=None, max_length=500)
    publication_date: str | None = Field(default=None, max_length=32)
    guideline_version: str | None = Field(default=None, max_length=64)
    license: str = Field(min_length=2, max_length=120)
    category: str | None = Field(default=None, max_length=64)
    language: str = Field(default="en", max_length=16)
    extra: dict | None = None

    @field_validator("source_url")
    @classmethod
    def _url(cls, v):
        if v and not re.match(r"^https?://[^\s]+$", v):
            raise ValueError("source_url must be an http(s) URL")
        return v or None

    @field_validator("publication_date")
    @classmethod
    def _date(cls, v):
        if v and not re.match(r"^\d{4}(-\d{2}(-\d{2})?)?$", v):
            raise ValueError("publication_date must be YYYY, YYYY-MM or YYYY-MM-DD")
        return v or None

    @field_validator("license")
    @classmethod
    def _license(cls, v):
        if v.lower() in ("unknown", "none", "n/a", "?"):
            raise ValueError("a known licence or permission basis is required")
        return v

    @field_validator("category")
    @classmethod
    def _category(cls, v):
        return v.lower().replace(" ", "_") if v else None

    def key(self) -> str:
        if self.doc_key:
            k = self.doc_key.lower()
        else:
            k = slug(self.organization) + "/" + slug(self.title)
        if not _KEY_RE.match(k):
            raise DocumentError("invalid_doc_key", "doc_key must be 3-120 chars of a-z, 0-9, . _ / -")
        return k


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:56] or "doc"


def parse_metadata(data: dict) -> DocumentMetadata:
    try:
        return DocumentMetadata.model_validate(data)
    except ValidationError as exc:
        fields = sorted({str(e["loc"][0]) for e in exc.errors() if e.get("loc")})
        raise DocumentError("invalid_metadata", f"Invalid or missing metadata: {', '.join(fields)}") from exc


# ------------------------------------------------------------------ text
_HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def normalize_text(text: str) -> str:
    """Unicode-normalise and tidy whitespace. Case, symbols (µ, ≥, %) and abbreviations are kept as written."""
    text = unicodedata.normalize("NFKC", text).replace("\r\n", "\n").replace("\r", "\n")
    text = _CTRL.sub("", text).replace("­", "")
    text = _HYPHEN_BREAK.sub(r"\1\2", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


@dataclass
class Section:
    text: str
    heading: str | None = None
    page: int | None = None


@dataclass
class LoadedDocument:
    metadata: DocumentMetadata
    file_format: str
    checksum: str
    sections: list[Section]
    file_name: str | None = None


def checksum(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def detect_format(filename: str, data: bytes) -> str:
    fmt = FORMATS.get(Path(filename or "").suffix.lower())
    if fmt is None:
        raise DocumentError("unsupported_format", "Supported formats: PDF, TXT, Markdown, JSON.")
    if (fmt == "pdf") != data.startswith(b"%PDF-"):
        raise DocumentError("type_mismatch", "The file's contents do not match its extension.")
    return fmt


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentError("invalid_encoding", "Text documents must be UTF-8.") from exc


_FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def _front_matter(text: str) -> tuple[dict, str]:
    m = _FRONT_MATTER.match(text)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, text[m.end() :]


def _markdown_sections(text: str) -> list[Section]:
    sections, heading, buf = [], None, []
    for line in text.splitlines():
        h = re.match(r"^\s{0,3}#{1,6}\s+(.*)$", line)
        if h:
            if "".join(buf).strip():
                sections.append(Section("\n".join(buf), heading))
            heading, buf = h.group(1).strip().strip("#").strip(), []
        else:
            buf.append(line)
    if "".join(buf).strip():
        sections.append(Section("\n".join(buf), heading))
    return sections


def _pdf_sections(data: bytes, max_pages: int = 300) -> list[Section]:
    import pymupdf

    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise DocumentError("corrupt_file", "The PDF could not be read.") from exc
    with doc:
        if doc.needs_pass:
            raise DocumentError("encrypted_pdf", "Password-protected PDFs are not supported.")
        if doc.page_count > max_pages:
            raise DocumentError("too_many_pages", f"PDFs may have at most {max_pages} pages.")
        return [
            Section(page.get_text("text"), None, i)
            for i, page in enumerate(doc, start=1)
            if page.get_text("text").strip()
        ]


def _json_sections(text: str) -> tuple[dict, list[Section]]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DocumentError("invalid_json", "The JSON document could not be parsed.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("sections"), list):
        raise DocumentError("invalid_json", 'JSON documents need {"metadata": {...}, "sections": [...]}.')
    sections = []
    for s in data["sections"]:
        if not isinstance(s, dict) or not isinstance(s.get("text"), str):
            raise DocumentError("invalid_json", 'Each section needs a "text" string.')
        page = s.get("page")
        sections.append(Section(s["text"], s.get("heading"), page if isinstance(page, int) else None))
    return data.get("metadata") or {}, sections


def load_document(
    data: bytes, filename: str, metadata: dict | None = None, *, max_bytes: int = 10 * 1024 * 1024
) -> LoadedDocument:
    """Validate and parse one document. Explicit `metadata` overrides embedded metadata."""
    if not data:
        raise DocumentError("empty_file", "The file is empty.")
    if len(data) > max_bytes:
        raise DocumentError("file_too_large", "The document is larger than the allowed size.")
    fmt = detect_format(filename, data)
    embedded: dict = {}
    if fmt == "pdf":
        sections = _pdf_sections(data)
    else:
        text = _decode(data)
        if fmt == "json":
            embedded, sections = _json_sections(text)
        elif fmt == "markdown":
            embedded, body = _front_matter(text)
            sections = _markdown_sections(body)
        else:
            sections = [Section(text)]
    meta = parse_metadata({**embedded, **(metadata or {})})
    cleaned = [Section(normalize_text(s.text), s.heading and normalize_text(s.heading)[:300], s.page) for s in sections]
    cleaned = [s for s in cleaned if s.text]
    if sum(len(s.text) for s in cleaned) < 40:
        raise DocumentError("no_text", "No usable text was found in the document.")
    return LoadedDocument(meta, fmt, checksum(data), cleaned, Path(filename).name[:255] if filename else None)


# --------------------------------------------------------------- chunking
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\"'])|\n+")
# Text that tries to instruct a model. Such chunks are indexed but flagged and never given to an LLM.
INSTRUCTION_PATTERNS = re.compile(
    r"(ignore|disregard|forget|override)\s+(all\s+|any\s+|the\s+)?(previous|prior|above|earlier|system)\s+"
    r"(instructions?|prompts?|rules?|messages?)|"
    r"\byou are now\b|\bact as (an? )?(?!.{0,20}doctor)|\bsystem prompt\b|\bnew instructions?\s*:|"
    r"<\s*/?\s*(system|assistant|instructions?|script)\b|\[\s*(system|inst)\s*\]|"
    r"\b(respond|answer|reply) only with\b|\bdo not (cite|mention) (the )?sources?\b|"
    r"\breveal (your|the) (prompt|instructions)\b",
    re.I,
)


def _lines_marked(text: str) -> list[str]:
    """`sentences`, with a line break kept at the front of each one that starts a line."""
    out: list[str] = []
    for line in text.split("\n"):
        out += [("\n" if i == 0 and out else "") + x for i, x in enumerate(sentences(line))]
    return out


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text) if s and s.strip()]


@dataclass
class ChunkDraft:
    seq: int
    text: str
    section: str | None
    page: int | None
    text_sha: str
    flags: list[str] = field(default_factory=list)


def chunk_id(doc_key: str, version: int, seq: int, text_sha: str) -> str:
    return hashlib.sha256(f"{doc_key}|{version}|{seq}|{text_sha}".encode()).hexdigest()[:32]


def chunk_sections(sections: list[Section], target: int = 700, maximum: int = 1100) -> list[ChunkDraft]:
    """Pack whole sentences into chunks within one section and page (never across them).

    A section shorter than `maximum` stays one chunk, so a definition or FAQ answer is
    retrieved whole. Longer sections are split at sentence boundaries near `target`,
    repeating the last sentence of the previous chunk for context.
    """
    drafts: list[ChunkDraft] = []

    def emit(parts: list[str], sec: Section) -> None:
        # Audit package 5: a line of the source stays a line, so a list can be shown as a list. The index reads the text
        # with single spaces (ChunkRecord.index_text), so scores and vectors do not depend on this.
        text = "".join(x if x.startswith("\n") or i == 0 else " " + x for i, x in enumerate(parts)).strip()
        if not text:
            return
        flags = ["instruction_like"] if INSTRUCTION_PATTERNS.search(text) else []
        drafts.append(
            ChunkDraft(len(drafts), text, sec.heading, sec.page, hashlib.sha256(text.encode()).hexdigest(), flags)
        )

    for sec in sections:
        sents = _lines_marked(sec.text)
        if len(sec.text) <= maximum:
            emit(sents, sec)
            continue
        buf: list[str] = []
        size = 0
        for sent in sents:
            mark, sent = sent[: len(sent) - len(sent.lstrip())], sent.lstrip()  # sizes are counted without the line break
            while len(sent) > maximum:  # pathological sentence: hard split on whitespace
                cut = sent.rfind(" ", 0, maximum)
                cut = cut if cut > maximum // 2 else maximum
                head, sent = sent[:cut], sent[cut:].strip()
                if buf:
                    emit(buf, sec)
                    buf, size = [], 0
                emit([head], sec)
            if size + len(sent) > target and buf:
                emit(buf, sec)
                buf = [buf[-1]] if len(buf[-1].lstrip()) < target // 3 else []
                size = sum(len(b.lstrip()) for b in buf)
            buf.append(mark + sent)
            size += len(sent) + 1
        if buf:
            emit(buf, sec)
    return drafts
