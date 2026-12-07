"""Optional external PDF extraction via Docling Serve (C-17).

Keeps Ermes lightweight and offline by default: this module is only invoked when
``ERMES_DOCLING_URL`` is explicitly configured. If the external service is
unreachable, times out, or returns an empty result, callers fall back cleanly
to the built-in PDF parser + OCR without failing document ingestion.
"""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING

import httpx

if TYPE_CHECKING:
    from core.document_parser import SourceUnit

_logger = logging.getLogger("ermes.docling")


def _markdown_to_units(markdown_text: str) -> list[SourceUnit]:
    from core.document_parser import SourceUnit

    normalized = markdown_text.replace("\r\n", "\n").strip()
    if not normalized:
        return []
    sections = re.split(r"(?m)^(#{1,6}\s+.+)$", normalized)
    units: list[SourceUnit] = []
    heading = "Documento"
    for part in sections:
        part = part.strip()
        if not part:
            continue
        if part.startswith("#"):
            heading = part.lstrip("#").strip()
        else:
            units.append(SourceUnit(part, f"Sezione: {heading} (Docling)"))
    return units or [SourceUnit(normalized, "Documento (Docling)")]


def extract_pdf_via_docling(
    filename: str,
    content: bytes,
    base_url: str,
    timeout_seconds: float = 60.0,
) -> list[SourceUnit] | None:
    """Send a PDF to a Docling Serve instance and return structured SourceUnits.

    Returns ``None`` on any transport, HTTP, or payload error so the caller can
    fall back to the built-in parser.
    """
    endpoint = f"{base_url.rstrip('/')}/v1/convert/file"
    try:
        response = httpx.post(
            endpoint,
            files={"files": (filename, content, "application/pdf")},
            data={"to_formats": "md", "do_table_structure": "true"},
            timeout=timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        _logger.warning("Docling Serve non disponibile (%s), ripiego sul parser PDF interno", exc)
        return None

    md_content = ""
    if isinstance(payload, dict):
        doc_obj = payload.get("document")
        if isinstance(doc_obj, dict):
            md_content = str(doc_obj.get("md_content") or "")
        if not md_content:
            md_content = str(payload.get("md_content") or payload.get("markdown") or "")

    units = _markdown_to_units(md_content)
    if not units:
        _logger.warning("Docling Serve ha restituito testo vuoto per %s, ripiego sul parser interno", filename)
        return None
    return units
