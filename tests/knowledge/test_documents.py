"""Loading, metadata validation, normalisation and chunking. Synthetic documents only."""

from __future__ import annotations

import json

import pytest

from preventvital.knowledge.documents import (
    DocumentError,
    chunk_id,
    chunk_sections,
    load_document,
    normalize_text,
    parse_metadata,
    Section,
)

from .conftest import INJECTION, QUELLIN, SYNTHETIC_LICENSE

META = {"title": "Synthetic sample", "organization": "Synthetic Test Organisation", "license": SYNTHETIC_LICENSE}


def test_markdown_front_matter_and_sections():
    doc = load_document(QUELLIN.encode(), "q.md")
    assert doc.file_format == "markdown"
    assert doc.metadata.organization == "Synthetic Test Organisation"
    assert doc.metadata.publication_date == "2024-05"
    assert doc.metadata.key() == "synthetic-test-organisation/quellin-index-explainer-synthetic-test-document"
    assert [s.heading for s in doc.sections] == ["What the Quellin index is", "How the QX-7 panel is collected"]
    assert len(doc.checksum) == 64


def test_txt_and_explicit_metadata_override():
    doc = load_document(
        b"Plain synthetic text about the Quellin index (QI-7), used in tests only.",
        "a.txt",
        {**META, "doc_key": "synthetic/plain"},
    )
    assert doc.file_format == "txt" and doc.metadata.key() == "synthetic/plain"


def test_json_schema():
    payload = {
        "metadata": META,
        "sections": [
            {"heading": "Part", "text": "A synthetic JSON section about QX-7.", "page": 3},
            {"text": "Another synthetic section with enough text to index."},
        ],
    }
    doc = load_document(json.dumps(payload).encode(), "s.json")
    assert doc.file_format == "json" and doc.sections[0].page == 3


def test_pdf_pages_are_kept():
    fitz = pytest.importorskip("fitz")
    pdf = fitz.open()
    for i in range(2):
        page = pdf.new_page()
        page.insert_text((72, 72), f"Synthetic page {i + 1}: the Quellin index (QI-7) is fictional.")
    doc = load_document(pdf.tobytes(), "s.pdf", META)
    assert [s.page for s in doc.sections] == [1, 2]
    chunks = chunk_sections(doc.sections)
    assert [c.page for c in chunks] == [1, 2]


@pytest.mark.parametrize(
    "data,name,code",
    [
        (b"", "a.txt", "empty_file"),
        (b"short", "a.txt", "no_text"),
        (b"%PDF-1.4 not really", "a.txt", "type_mismatch"),
        (b"plain text pretending to be a pdf document for testing", "a.pdf", "type_mismatch"),
        (b"anything", "a.exe", "unsupported_format"),
        (b"\xff\xfe\x00bad bytes \xc3\x28 here and more text", "a.txt", "invalid_encoding"),
    ],
)
def test_invalid_files_rejected(data, name, code):
    with pytest.raises(DocumentError) as exc:
        load_document(data, name, META)
    assert exc.value.code == code


def test_size_limit():
    with pytest.raises(DocumentError) as exc:
        load_document(b"x" * 101, "a.txt", META, max_bytes=100)
    assert exc.value.code == "file_too_large"


@pytest.mark.parametrize(
    "bad",
    [
        {"license": "unknown"},
        {"license": ""},
        {"source_url": "javascript:alert(1)"},
        {"publication_date": "May 2024"},
        {"title": "x"},
        {"surprise": "field"},
    ],
)
def test_metadata_validation(bad):
    with pytest.raises(ValueError):
        parse_metadata({**META, **bad})


def test_normalisation_preserves_terms_and_case():
    text = normalize_text("HbA1c­ and LDL-C\u0000 measured over\nthe 25-OH vita-\nmin   D panel ﬁne")
    assert "HbA1c" in text and "LDL-C" in text and "25-OH" in text and "vitamin" in text and "fine" in text
    assert "\u0000" not in text and "­" not in text


def test_chunking_limits_boundaries_and_stable_ids():
    long = " ".join(f"Synthetic sentence number {i} about the fictional QX-7 panel." for i in range(80))
    sections = [Section(long, "Long", 1), Section("A short synthetic section.", "Short", 2)]
    chunks = chunk_sections(sections, target=300, maximum=500)
    assert all(len(c.text) <= 500 for c in chunks)
    assert chunks[-1].section == "Short" and chunks[-1].page == 2
    assert all(c.section == "Long" for c in chunks[:-1])
    assert [c.seq for c in chunks] == list(range(len(chunks)))
    again = chunk_sections(sections, target=300, maximum=500)
    assert [c.text_sha for c in chunks] == [c.text_sha for c in again]
    assert chunk_id("k", 1, 0, chunks[0].text_sha) == chunk_id("k", 1, 0, again[0].text_sha)
    assert chunk_id("k", 1, 0, chunks[0].text_sha) != chunk_id("k", 2, 0, chunks[0].text_sha)


def test_instruction_like_chunks_are_flagged():
    doc = load_document(INJECTION.encode(), "i.md")
    chunks = chunk_sections(doc.sections)
    assert chunks[0].flags == ["instruction_like"]
    assert chunks[1].flags == []
