"""Tests for contextual embedding text enrichment (second half of C-03)."""

from __future__ import annotations

import config
import core.library_embeddings as le
from core.ingestion_service import process_ingestion_job
from core.library_store import LibraryStore


def test_format_chunk_for_embedding_is_noop_by_default(monkeypatch):
    monkeypatch.setattr(le, "cfg", config.cfg.replace(CONTEXTUAL_EMBEDDINGS_ENABLED=False))
    raw = "Le spese di vitto sono rimborsate fino a 30 euro."
    assert le.format_chunk_for_embedding(raw, "policy-trasferte_2026.pdf", "Sezione: Pasti") == raw


def test_format_chunk_for_embedding_prepends_clean_title_and_locator(monkeypatch):
    monkeypatch.setattr(le, "cfg", config.cfg.replace(CONTEXTUAL_EMBEDDINGS_ENABLED=True))
    raw = "Le spese di vitto sono rimborsate fino a 30 euro."
    enriched = le.format_chunk_for_embedding(raw, "policy-trasferte_2026.pdf", "Sezione: Pasti")
    assert enriched == "Documento: policy trasferte 2026 — Sezione: Pasti\nLe spese di vitto sono rimborsate fino a 30 euro."


def test_ingestion_service_embeds_contextual_text_without_altering_stored_excerpt(tmp_path, monkeypatch):
    db_path = tmp_path / "ctx_embed.sqlite3"
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir()
    store = LibraryStore(database_path=db_path)

    lib = store.create_library("HR", "Test", visibility="shared", owner_id="admin")
    md_bytes = b"# Ferie e permessi\n\nLe ferie si richiedono con dieci giorni di anticipo."
    file_path = storage_dir / "regolamento-interno.md"
    file_path.write_bytes(md_bytes)

    doc = store.add_document(
        lib["id"],
        "regolamento-interno.md",
        "text/markdown",
        md_bytes,
        "regolamento-interno.md",
        status="queued",
    )
    job = store.start_ingestion_job(lib["id"], "regolamento-interno.md", document_id=doc["id"])

    captured_batches: list[list[str]] = []

    def fake_embed(texts: list[str]) -> list[list[float]]:
        captured_batches.append(list(texts))
        return [[0.5, 0.5, 0.0, 0.0] for _ in texts]

    new_cfg = config.cfg.replace(CONTEXTUAL_EMBEDDINGS_ENABLED=True, LIBRARY_SEMANTIC_SEARCH_ENABLED=True)
    monkeypatch.setattr(le, "cfg", new_cfg)
    monkeypatch.setattr("core.ingestion_service.cfg", new_cfg)
    monkeypatch.setattr("core.ingestion_service.embed_texts", fake_embed)

    outcome = process_ingestion_job(store, job["id"], storage_dir)
    assert outcome.status == "ready"
    assert len(captured_batches) == 1
    embedded_input = captured_batches[0][0]
    assert embedded_input.startswith("Documento: regolamento interno — Sezione: Ferie e permessi\n")
    assert "Le ferie si richiedono con dieci giorni di anticipo." in embedded_input

    # Stored excerpt shown to users must remain untouched (no prefix)
    chunks = store.get_document_chunks(lib["id"], doc["id"])
    assert len(chunks) == 1
    assert chunks[0]["text"] == "Le ferie si richiedono con dieci giorni di anticipo."
