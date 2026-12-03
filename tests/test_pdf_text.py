"""Lettura dei PDF in un processo separato con un tempo massimo (voce C-15)."""

from __future__ import annotations

import multiprocessing
from io import BytesIO

import pytest

import config
from core.document_parser import DocumentParseError, extract_source_units
from core.pdf_text import PdfReadTimeoutError, extract_pdf_pages


def _pdf_with_text(text: str) -> bytes:
    """Un PDF vero di una pagina con del testo, scritto a mano (nessuna dipendenza in piu')."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = BytesIO(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


def test_a_pdf_is_read_in_a_separate_process():
    assert extract_pdf_pages(_pdf_with_text("Orario uffici 8-17"), timeout_seconds=60) == ["Orario uffici 8-17"]
    assert multiprocessing.active_children() == []


def test_the_reader_is_closed_when_time_runs_out():
    # Avviare un processo richiede ben piu' di un millisecondo: il tempo scade
    # sempre, ed e' il percorso che chiude un PDF che blocca il lettore.
    with pytest.raises(PdfReadTimeoutError):
        extract_pdf_pages(_pdf_with_text("Qualunque"), timeout_seconds=0.001)
    assert multiprocessing.active_children() == []


def test_a_timeout_becomes_a_clear_document_error(monkeypatch):
    monkeypatch.setattr("config.cfg", config.cfg.replace(PDF_TIMEOUT_SECONDS=0.001))
    with pytest.raises(DocumentParseError, match="oltre"):
        extract_source_units("lento.pdf", _pdf_with_text("Qualunque"))


def test_a_broken_pdf_reports_the_reader_error():
    with pytest.raises(RuntimeError):
        extract_pdf_pages(b"%PDF-1.4\nnon e' un pdf", timeout_seconds=60)


def test_zero_keeps_the_old_in_process_reading():
    assert extract_pdf_pages(_pdf_with_text("Stesso processo"), timeout_seconds=0) == ["Stesso processo"]
