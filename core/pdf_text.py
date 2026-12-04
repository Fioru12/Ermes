"""Testo delle pagine di un PDF, letto in un processo separato con un tempo massimo.

Voce C-15 del catalogo (docs/CATALOGO_IDEE_COMPETITOR.md). pypdf girava nello
stesso processo di Ermes, senza limite di tempo: un PDF costruito male, per
errore o apposta, poteva tenere occupata l'importazione all'infinito o far
cadere il processo. Ora la lettura gira in un processo figlio: se supera
ERMES_PDF_TIMEOUT_SECONDS viene chiuso, il documento va in errore con un
messaggio chiaro e gli altri file continuano. Idea da Onyx
(backend/onyx/file_processing/pdfium_text.py, MIT), scritta da capo.

Il processo figlio parte con "spawn", lo stesso metodo su Windows e su Linux,
e importa solo pypdf. Non e' un processo demone, cosi' funziona anche quando
chi importa gira a sua volta dentro un processo di lavoro. Con "spawn" il figlio
rilegge il file di avvio del programma: chi avvia Ermes da uno script proprio
deve mettere l'avvio sotto `if __name__ == "__main__":` (uvicorn, i lanciatori
e scripts/run_worker.py lo fanno gia').
"""

from __future__ import annotations

import multiprocessing
from dataclasses import dataclass
from io import BytesIO
from typing import Any


class PdfReadTimeoutError(Exception):
    """La lettura del PDF ha superato il tempo massimo."""


@dataclass(frozen=True)
class PdfContent:
    """Il testo di ogni pagina e, se il PDF ha segnalibri, la sezione di ogni pagina."""

    pages: list[str]
    sections: list[str]  # "" dove non c'e' un segnalibro


def _outline_entries(reader: Any, items: Any, out: list[tuple[int, str]]) -> None:
    for item in items:
        if isinstance(item, list):
            _outline_entries(reader, item, out)
            continue
        try:
            page = reader.get_destination_page_number(item)
            title = " ".join(str(item.title or "").split())
        except Exception:  # un segnalibro rotto non deve fermare la lettura
            continue
        if page is not None and page >= 0 and title:
            out.append((page, title))


def page_sections(reader: Any) -> list[str]:
    """Per ogni pagina, il titolo dell'ultimo segnalibro che inizia entro quella pagina.

    Voce C-14 del catalogo, idea da RAGFlow. Senza segnalibri, tutte stringhe vuote.
    """
    entries: list[tuple[int, str]] = []
    try:
        _outline_entries(reader, reader.outline, entries)
    except Exception:
        entries = []
    entries.sort(key=lambda entry: entry[0])  # stabile: a parita' di pagina resta l'ordine del PDF
    sections: list[str] = []
    current = ""
    position = 0
    for page in range(len(reader.pages)):
        while position < len(entries) and entries[position][0] <= page:
            current = entries[position][1]
            position += 1
        sections.append(current)
    return sections


def read_pdf(content: bytes) -> PdfContent:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(content))
    pages = [(page.extract_text() or "").strip() for page in reader.pages]
    return PdfContent(pages, page_sections(reader))


def pages_text(content: bytes) -> list[str]:
    """Il testo di ogni pagina, nell'ordine; stringa vuota per le pagine senza testo."""
    return read_pdf(content).pages


def _child(connection: Any, content: bytes) -> None:
    try:
        connection.send(("ok", read_pdf(content)))
    except BaseException as error:  # tutto torna al padre come errore leggibile
        connection.send(("error", f"{type(error).__name__}: {error}"))
    finally:
        connection.close()


def extract_pdf_pages(content: bytes, timeout_seconds: float) -> list[str]:
    """Come `pages_text`, ma in un processo separato chiuso allo scadere del tempo."""
    return extract_pdf(content, timeout_seconds).pages


def extract_pdf(content: bytes, timeout_seconds: float) -> PdfContent:
    """Come `read_pdf`, ma in un processo separato chiuso allo scadere del tempo.

    Con `timeout_seconds` <= 0 legge nello stesso processo, senza limite: e'
    il comportamento di prima, lasciato per chi lo sceglie esplicitamente.
    """
    if timeout_seconds <= 0:
        return read_pdf(content)
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=_child, args=(sender, content), daemon=False)
    process.start()
    sender.close()
    try:
        if not receiver.poll(timeout_seconds):
            raise PdfReadTimeoutError(f"lettura del PDF oltre {timeout_seconds:g} secondi")
        try:
            status, payload = receiver.recv()
        except EOFError:
            # Il figlio e' caduto senza rispondere (per esempio un crash nel lettore).
            raise RuntimeError("il lettore PDF si e' interrotto") from None
    finally:
        if process.is_alive():
            process.kill()
        process.join(5)
        receiver.close()
    if status != "ok":
        raise RuntimeError(payload)
    result: PdfContent = payload
    return result
