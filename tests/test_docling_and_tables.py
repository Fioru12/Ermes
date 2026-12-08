"""Tests for table-aware Markdown chunking (C-08) and optional Docling Serve extraction (C-17)."""

from __future__ import annotations

import httpx

import config
from core.docling_extractor import extract_pdf_via_docling
from core.document_parser import SourceUnit, extract_source_units, split_into_chunks


def test_long_markdown_table_repeats_header_in_every_chunk():
    header = "| Codice | Prodotto | Prezzo | Consegna |"
    sep = "| --- | --- | --- | --- |"
    rows = [f"| A-{i:03d} | Componente meccanico serie {i} | {10 + i},00 EUR | {24 + i} ore |" for i in range(1, 26)]
    table_md = "\n".join([header, sep, *rows])

    chunks = split_into_chunks(table_md, max_chars=400, overlap_chars=60)
    assert len(chunks) >= 3
    for chunk in chunks:
        lines = chunk.splitlines()
        assert lines[0] == header
        assert lines[1] == sep
        assert len(lines) >= 3
    # Every data row must be preserved intact across the chunks
    all_body_rows = [line for c in chunks for line in c.splitlines()[2:]]
    assert all_body_rows == rows


def test_docx_style_pipe_table_without_outer_pipes_repeats_header():
    header = "Articolo | Quantita | Note"
    sep = "--- | --- | ---"
    rows = [f"ART-{i} | {i * 10} pz | Fornitura standard lotto {i}" for i in range(1, 15)]
    table_md = "\n".join([header, sep, *rows])

    chunks = split_into_chunks(table_md, max_chars=250, overlap_chars=40)
    assert len(chunks) >= 2
    for chunk in chunks:
        lines = chunk.splitlines()
        assert lines[0] == header
        assert lines[1] == sep


def test_docling_extractor_parses_v1_markdown_into_sections(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "document": {
                    "md_content": (
                        "# Listino 2026\n\n"
                        "| Codice | Prezzo |\n| --- | --- |\n| C45 | 12 EUR |\n\n"
                        "## Condizioni\n\nConsegna entro 5 giorni."
                    )
                }
            }

    captured: dict = {}

    def fake_post(url, files=None, data=None, timeout=None):
        captured["url"] = url
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(httpx, "post", fake_post)
    units = extract_pdf_via_docling("listino.pdf", b"%PDF-1.4", "http://docling:5001/", timeout_seconds=30.0)
    assert captured["url"] == "http://docling:5001/v1/convert/file"
    assert captured["timeout"] == 30.0
    assert units is not None
    assert len(units) == 2
    assert units[0].locator == "Sezione: Listino 2026 (Docling)"
    assert "| C45 | 12 EUR |" in units[0].text
    assert units[1].locator == "Sezione: Condizioni (Docling)"


def test_docling_extractor_returns_none_on_error(monkeypatch):
    def fake_post(*args, **kwargs):
        raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr(httpx, "post", fake_post)
    assert extract_pdf_via_docling("doc.pdf", b"%PDF-1.4", "http://docling:5001") is None


def test_extract_source_units_uses_docling_and_falls_back_cleanly(monkeypatch):
    monkeypatch.setattr(config, "cfg", config.cfg.replace(DOCLING_URL="http://docling:5001"))

    # Case 1: Docling succeeds
    monkeypatch.setattr(
        "core.docling_extractor.extract_pdf_via_docling",
        lambda filename, content, base_url, timeout: [SourceUnit("| A | B |\n|---|---|\n| 1 | 2 |", "Sezione: Tabella (Docling)")],
    )
    units = extract_source_units("listino.pdf", b"%PDF-1.4")
    assert len(units) == 1
    assert units[0].locator == "Sezione: Tabella (Docling)"

    # Case 2: Docling fails -> falls back to built-in extract_pdf
    monkeypatch.setattr("core.docling_extractor.extract_pdf_via_docling", lambda *a, **k: None)

    class FakePdf:
        pages = ["Contenuto estratto dal parser interno."]
        sections = ["Introduzione"]

    monkeypatch.setattr("core.pdf_text.extract_pdf", lambda content, timeout: FakePdf())
    fallback_units = extract_source_units("listino.pdf", b"%PDF-1.4")
    assert len(fallback_units) == 1
    assert "Contenuto estratto dal parser interno." in fallback_units[0].text


def test_docling_citations_keep_the_page_number():
    from core.docling_extractor import _PAGE_BREAK, _markdown_to_units

    units = _markdown_to_units(f"# Ferie\n\nPrima pagina.\n\n{_PAGE_BREAK}\n\nSeconda pagina.")

    assert [(u.locator, u.text) for u in units] == [
        ("Sezione: Ferie (Docling), Pagina 1", "Prima pagina."),
        ("Sezione: Ferie (Docling), Pagina 2", "Seconda pagina."),
    ]


def test_docling_does_not_invent_a_page_number_without_page_breaks():
    from core.docling_extractor import _markdown_to_units

    assert _markdown_to_units("# Ferie\n\nTesto.")[0].locator == "Sezione: Ferie (Docling)"
