"""Completa i vettori mancanti, in sottofondo.

Senza, tre situazioni normali lasciavano una biblioteca a ricerca per sole
parole con la ricerca semantica accesa, e niente lo diceva:

* documenti caricati prima di accendere la ricerca semantica;
* Ollama lento o spento durante un caricamento: il documento risultava
  "pronto" ma senza vettori, e nessuno ci riprovava;
* cambio di ``ERMES_EMBED_MODEL_ID``: i vettori vecchi non sono confrontabili
  con quelli nuovi.

Il lavoro e' ripetibile: ogni giro chiede al database che cosa manca. Con piu'
repliche due processi possono calcolare lo stesso documento, che costa tempo ma
non produce dati sbagliati (``store_chunk_embeddings`` controlla i passaggi).
"""

from __future__ import annotations

import logging
import threading
from collections import Counter

from config import cfg
from core.library_embeddings import embed_passages, embed_texts
from core.library_store import LibraryStore
from core.library_store.common import LibraryNotFoundError

_logger = logging.getLogger("ermes.embeddings")

INTERVALLO_SECONDI = 60.0
# Dopo tanti insuccessi con Ollama funzionante il problema e' il documento:
# si smette di riprovarlo fino al prossimo avvio.
_MAX_TENTATIVI = 3


def backfill_once(
    store: LibraryStore, failures: Counter[str] | None = None, stop: threading.Event | None = None
) -> dict[str, int]:
    """Un giro su tutti i documenti a cui mancano vettori del modello attuale."""
    esito = {"completed": 0, "failed": 0}
    if not cfg.LIBRARY_SEMANTIC_SEARCH_ENABLED:
        return esito
    failures = Counter() if failures is None else failures
    for documento in store.documents_missing_embeddings(cfg.EMBED_MODEL_ID):
        if stop is not None and stop.is_set():
            break
        document_id = documento["document_id"]
        if failures[document_id] >= _MAX_TENTATIVI:
            continue
        chunks = store.chunks_for_embedding(document_id)
        embeddings = embed_passages([(c["text"], c["source_locator"]) for c in chunks], documento["filename"])
        if not embeddings:
            esito["failed"] += 1
            # Distinguere "Ollama non risponde" da "questo documento non passa":
            # nel primo caso insistere sugli altri e' solo attesa.
            if not embed_texts(["prova"]):
                _logger.warning("Modello di embedding non disponibile: vettori mancanti rimandati al prossimo giro")
                break
            failures[document_id] += 1
            continue
        try:
            salvati = store.store_chunk_embeddings(
                documento["library_id"],
                document_id,
                embeddings,
                cfg.EMBED_MODEL_ID,
                chunk_ids=[c["id"] for c in chunks],
            )
        except LibraryNotFoundError:
            continue  # cancellato mentre si calcolava
        if salvati:
            esito["completed"] += 1
    if esito["completed"]:
        _logger.info("Vettori completati per %d documenti", esito["completed"])
    return esito


def start_backfill_thread(
    store: LibraryStore, stop_event: threading.Event, interval_sec: float = INTERVALLO_SECONDI
) -> threading.Thread | None:
    """Avvia il ciclo; None se la ricerca semantica e' spenta."""
    if not cfg.LIBRARY_SEMANTIC_SEARCH_ENABLED:
        return None

    def ciclo() -> None:
        failures: Counter[str] = Counter()
        while not stop_event.is_set():
            try:
                backfill_once(store, failures, stop_event)
            except Exception as error:
                _logger.warning("Completamento dei vettori non riuscito: %s", error)
            stop_event.wait(interval_sec)

    thread = threading.Thread(target=ciclo, name="ermes-embedding-backfill", daemon=True)
    thread.start()
    return thread
