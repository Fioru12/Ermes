"""Local persistent ingestion worker for the Ermes v0.1 library flow."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from config import cfg
from core.document_parser import DocumentParseError, chunk_source_units, extract_source_units
from core.library_embeddings import embed_texts, format_chunk_for_embedding
from core.library_store import LibraryStore, resolve_storage_path


@dataclass(frozen=True)
class IngestionOutcome:
    """Cosa e' successo al job, per chi decide se riprovare.

    `transient` e' True quando la causa non sta nel documento: un modello di
    embedding irraggiungibile, un errore di I/O, un'eccezione inattesa.
    Un documento illeggibile (DocumentParseError) non e' transitorio —
    riprovarlo produrrebbe lo stesso errore.
    """

    status: str  # "ready" | "failed" | "skipped"
    transient: bool = False
    error: str = ""


def process_claimed_job(store: LibraryStore, job: dict, storage_root: str | Path) -> IngestionOutcome:
    """Parse one already-claimed job. It never exposes a partially built index."""
    job_id = job["id"]
    document_id = job.get("document_id")
    try:
        if not document_id:
            raise DocumentParseError("Job senza documento associato")
        document = store.get_document(job["library_id"], document_id)
        from core.storage_provider import get_storage_provider

        storage = get_storage_provider()
        try:
            raw_bytes = storage.get(document["storage_path"])
        except Exception:
            path = resolve_storage_path(document["storage_path"], storage_root)
            path.resolve().relative_to(Path(storage_root).resolve())
            if not path.is_file():
                raise DocumentParseError("Originale non disponibile") from None
            raw_bytes = path.read_bytes()

        units = extract_source_units(document["filename"], raw_bytes)
        if not units:
            raise DocumentParseError("Il documento non contiene testo estraibile")
        chunks = chunk_source_units(units)
        total_chunks = len(chunks)
        store.update_job_progress(job_id, processed_chunks=0, total_chunks=total_chunks)

        store.replace_document_index(
            job["library_id"],
            document_id,
            "\n\n".join(unit.text for unit in units),
            len(units),
            chunks,
        )

        batch_size = 16
        all_embeddings = []
        for i in range(0, total_chunks, batch_size):
            batch = [
                format_chunk_for_embedding(text, document["filename"], locator)
                for text, locator in chunks[i : i + batch_size]
            ]
            batch_embs = embed_texts(batch)
            all_embeddings.extend(batch_embs)
            store.update_job_progress(
                job_id, processed_chunks=min(total_chunks, i + len(batch)), total_chunks=total_chunks
            )

        if all_embeddings:
            store.store_chunk_embeddings(job["library_id"], document_id, all_embeddings, cfg.EMBED_MODEL_ID)

        store.finish_ingestion_job(job_id, "ready", document_id=document_id)
        store.update_job_progress(job_id, processed_chunks=total_chunks, total_chunks=total_chunks)
        _record_job_metric("ready")
        return IngestionOutcome("ready")
    except Exception as error:
        if document_id:
            store.mark_document_status(job["library_id"], document_id, "failed")
        transient = not isinstance(error, DocumentParseError)
        message = str(error) if isinstance(error, DocumentParseError) else "Errore durante l'indicizzazione"
        store.finish_ingestion_job(job_id, "failed", document_id=document_id, error_message=message)
        _record_job_metric("failed")
        return IngestionOutcome("failed", transient=transient, error=message)


def process_ingestion_job(store: LibraryStore, job_id: str, storage_root: str | Path) -> IngestionOutcome:
    """Parse one job, claiming it first. It never exposes a partially built index."""
    job = store.claim_ingestion_job(job_id)
    if job is None:
        return IngestionOutcome("skipped")
    return process_claimed_job(store, job, storage_root)



def _record_job_metric(status: str) -> None:
    """Metrica best-effort: un problema di observability non deve rompere l'ingestione."""
    try:
        from core.metrics import INGESTION_JOBS

        INGESTION_JOBS.labels(status=status).inc()
    except Exception:  # pragma: no cover - solo se prometheus_client manca
        pass
