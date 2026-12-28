"""I vettori mancanti si vedono e si completano da soli (core/embedding_backfill.py).

Tutti i casi partono da uno store vero su SQLite temporaneo; di finto c'e' solo
la risposta del modello di embedding.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

import config
import core.embedding_backfill as backfill
from core.library_embeddings import embed_passages
from core.library_store import LibraryStore

MODELLO = "modello-attuale"


@pytest.fixture
def semantica_accesa(monkeypatch):
    test_cfg = config.cfg.replace(
        LIBRARY_SEMANTIC_SEARCH_ENABLED=True, EMBED_MODEL_ID=MODELLO, RERANKER_ENABLED=False, SEARCH_CACHE_ENABLED=True
    )
    for modulo in ("core.embedding_backfill", "core.library_embeddings", "core.library_store.search"):
        monkeypatch.setattr(f"{modulo}.cfg", test_cfg)
    return test_cfg


def _modello(monkeypatch, funzione) -> None:
    monkeypatch.setattr("core.library_embeddings.embed_texts", funzione)
    monkeypatch.setattr("core.embedding_backfill.embed_texts", funzione)


def _store(tmp_path: Path, passaggi: int = 1, nomi=("a.md",)) -> tuple[LibraryStore, str, list[str]]:
    store = LibraryStore(tmp_path / "v.sqlite3")
    library = store.create_library("Procedure")
    ids = [
        store.add_document(
            library["id"],
            nome,
            "text/markdown",
            nome.encode(),
            f"/tmp/{nome}",
            chunks=[(f"{nome} passaggio {i}", f"Sezione: {i}") for i in range(passaggi)],
        )["id"]
        for nome in nomi
    ]
    return store, library["id"], ids


def test_documents_loaded_before_semantic_search_get_their_vectors(tmp_path, semantica_accesa, monkeypatch):
    store, library_id, _ = _store(tmp_path, passaggi=40)
    _modello(monkeypatch, lambda testi: [[float(len(testi)), 1.0] for _ in testi])
    assert len(store.documents_missing_embeddings(MODELLO)) == 1

    assert backfill.backfill_once(store) == {"completed": 1, "failed": 0}

    assert store.documents_missing_embeddings(MODELLO) == []
    monkeypatch.setattr("core.library_store.search.embed_texts", lambda testi: [[1.0, 1.0]])
    _, profilo = store.search_with_profile(library_id, "passaggio")
    assert profilo["semantic_used"] is True
    assert profilo["semantic_indexed_chunks"] == 40


def test_nothing_happens_with_semantic_search_off(tmp_path, monkeypatch):
    store, _, _ = _store(tmp_path)
    monkeypatch.setattr(backfill, "cfg", config.cfg.replace(LIBRARY_SEMANTIC_SEARCH_ENABLED=False))

    assert backfill.backfill_once(store) == {"completed": 0, "failed": 0}
    assert backfill.start_backfill_thread(store, None) is None  # type: ignore[arg-type]


def test_vectors_of_another_model_are_replaced_and_never_compared(tmp_path, semantica_accesa, monkeypatch):
    store, library_id, (document_id,) = _store(tmp_path)
    store.store_chunk_embeddings(library_id, document_id, [[1.0, 0.0]], "modello-vecchio")
    monkeypatch.setattr("core.library_store.search.embed_texts", lambda testi: [[1.0, 0.0]])

    risultati, profilo = store.search_with_profile(library_id, "vacanze")
    assert risultati == [] and profilo["semantic_used"] is False

    _modello(monkeypatch, lambda testi: [[0.0, 1.0] for _ in testi])
    assert backfill.backfill_once(store)["completed"] == 1
    assert store.documents_missing_embeddings(MODELLO) == []


def test_the_status_page_counts_documents_still_waiting(tmp_path, semantica_accesa, monkeypatch):
    monkeypatch.setattr("core.library_store.ingestion.cfg", semantica_accesa)
    store, _, ids = _store(tmp_path)

    assert store.verify_index_consistency(tmp_path, MODELLO)["documents_awaiting_vectors"] == ids


def test_a_failed_batch_never_shifts_vectors_onto_the_wrong_passages():
    chiamate = []

    def al_secondo_gruppo_si_ferma(testi):
        chiamate.append(len(testi))
        return [] if len(chiamate) == 2 else [[1.0]] * len(testi)

    avanzamento: list[int] = []
    vettori = embed_passages([("testo", "")] * 40, "a.md", avanzamento.append, al_secondo_gruppo_si_ferma)

    assert vettori == []
    assert chiamate == [16, 16], "dopo un insuccesso non si aspetta il modello per ogni gruppo"
    assert avanzamento == [16, 32, 40]


def test_a_model_that_is_down_stops_the_round_and_is_retried_later(tmp_path, semantica_accesa, monkeypatch):
    store, _, _ = _store(tmp_path, nomi=("a.md", "b.md", "c.md"))
    chiamate = []
    _modello(monkeypatch, lambda testi: chiamate.append(testi) or [])
    insuccessi: Counter[str] = Counter()

    assert backfill.backfill_once(store, insuccessi) == {"completed": 0, "failed": 1}
    assert len(chiamate) == 2, "un documento e la prova, non tutti i documenti"
    assert not insuccessi, "non e' colpa del documento"

    _modello(monkeypatch, lambda testi: [[1.0]] * len(testi))
    assert backfill.backfill_once(store, insuccessi)["completed"] == 3


def test_a_document_the_model_refuses_does_not_block_the_others(tmp_path, semantica_accesa, monkeypatch):
    store, _, ids = _store(tmp_path, nomi=("a.md", "b.md", "c.md"))
    rifiutato = store.chunks_for_embedding(ids[0])[0]["text"]
    chiamate = []

    def modello(testi):
        chiamate.append(testi)
        return [] if rifiutato in testi else [[1.0]] * len(testi)

    _modello(monkeypatch, modello)
    insuccessi: Counter[str] = Counter()
    for _ in range(5):
        backfill.backfill_once(store, insuccessi)

    assert [d["document_id"] for d in store.documents_missing_embeddings(MODELLO)] == [ids[0]]
    assert sum(rifiutato in testi for testi in chiamate) == 3, "dopo tre tentativi si smette"


def test_vectors_are_not_attached_to_text_replaced_meanwhile(tmp_path, semantica_accesa, monkeypatch):
    store, library_id, (document_id,) = _store(tmp_path)

    def modello(testi):
        store.replace_document_index(library_id, document_id, "nuovo", 1, [("testo nuovo", "Sezione: 1")])
        return [[1.0]] * len(testi)

    _modello(monkeypatch, modello)

    assert backfill.backfill_once(store)["completed"] == 0
    assert len(store.documents_missing_embeddings(MODELLO)) == 1


def test_a_search_degraded_by_a_silent_model_is_not_cached(tmp_path, semantica_accesa, monkeypatch):
    from core.search_cache import get_search_cache

    get_search_cache().invalidate_all()
    store, library_id, (document_id,) = _store(tmp_path)
    store.store_chunk_embeddings(library_id, document_id, [[1.0, 0.0]], MODELLO)

    monkeypatch.setattr("core.library_store.search.embed_texts", lambda testi: [])
    _, guasto = store.search_with_profile(library_id, "passaggio")
    monkeypatch.setattr("core.library_store.search.embed_texts", lambda testi: [[1.0, 0.0]])
    _, ripreso = store.search_with_profile(library_id, "passaggio")

    assert guasto["semantic_used"] is False
    assert ripreso["semantic_used"] is True
