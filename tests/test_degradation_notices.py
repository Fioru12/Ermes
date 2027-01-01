"""Una funzione accesa che non ha funzionato si dice a chi legge la risposta.

`meta.evidence_verified` c'era gia', ma nessuna interfaccia lo mostrava: con
Ollama spento la risposta non controllata era identica a una controllata.
"""

from __future__ import annotations

import json

import pytest

import config
import core.evidence_verifier as verificatore
from api.libraries import ask
from core.library_store import LibraryStore

ALICE = {"username": "alice", "role": "viewer"}
DOMANDA = "entro quando la nota spese?"


@pytest.fixture
def biblioteca(tmp_path, monkeypatch):
    def accendi(**valori):
        nuova = config.cfg.replace(**valori)
        monkeypatch.setattr(config, "cfg", nuova)
        monkeypatch.setattr(ask, "cfg", nuova)

    monkeypatch.setattr(ask, "append_audit", lambda *a, **k: None)
    store = LibraryStore(tmp_path / "ermes.sqlite3")
    library = store.create_library("Amministrazione", "", "private", owner_id="alice")
    store.add_document(
        library["id"],
        "spese.md",
        "text/markdown",
        b"x",
        "x/spese.md",
        chunks=[("La nota spese va consegnata entro il quinto giorno lavorativo.", "Sezione: Scadenze")],
    )
    return store, library["id"], accendi


def _rispondi(store, library_id, stream: bool) -> dict:
    if not stream:
        return ask._answer_question(store, library_id, DOMANDA, 3, ALICE)
    ultimo = list(ask._answer_question_stream(store, library_id, DOMANDA, 3, ALICE))[-1]
    return json.loads(ultimo.split("data: ", 1)[1])


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize(
    ("accesa", "verdetto", "codici"),
    [
        (True, None, ["evidence_not_checked"]),
        (True, True, []),
        (True, False, ["unconfirmed_sections"]),
        (False, None, []),
    ],
    ids=["modello muto", "controllata", "scartata", "spenta per scelta"],
)
def test_the_reader_is_told_only_when_the_check_failed(biblioteca, monkeypatch, stream, accesa, verdetto, codici):
    store, library_id, accendi = biblioteca
    accendi(EVIDENCE_VERIFIER_ENABLED=accesa)
    monkeypatch.setattr(verificatore, "_passaggio_risponde", lambda d, p: verdetto)

    risposta = _rispondi(store, library_id, stream)

    assert [n["code"] for n in risposta["meta"]["notices"]] == codici


def test_an_unanswered_question_vector_is_declared_even_when_nothing_is_found(biblioteca, monkeypatch):
    """E' il caso in cui serve di piu': la risposta c'e', ma con altre parole."""
    store, library_id, accendi = biblioteca
    accendi(LIBRARY_SEMANTIC_SEARCH_ENABLED=True)
    monkeypatch.setattr(
        store, "search_with_profile", lambda *a, **k: ([], {"semantic_indexed_chunks": 1, "semantic_used": False})
    )

    risposta = _rispondi(store, library_id, stream=False)

    assert risposta["status"] == "abstained"
    assert [n["code"] for n in risposta["meta"]["notices"]] == ["keyword_only"]


def test_a_reopened_conversation_keeps_the_notice(biblioteca, monkeypatch):
    store, library_id, accendi = biblioteca
    accendi(EVIDENCE_VERIFIER_ENABLED=True)
    monkeypatch.setattr(verificatore, "_passaggio_risponde", lambda d, p: None)
    salvati = []
    monkeypatch.setattr(ask, "_record_conversation_messages", lambda **k: salvati.append(k["answer"]))

    _rispondi(store, library_id, stream=False)

    assert "Risposta non controllata" in salvati[0]


def test_chat_channels_put_the_notice_first(biblioteca, monkeypatch):
    """Telegram taglia i messaggi lunghi dal fondo: in coda l'avviso sparirebbe."""
    import asyncio

    from api import chat_webhooks

    store, library_id, accendi = biblioteca
    accendi(EVIDENCE_VERIFIER_ENABLED=True)
    monkeypatch.setattr(verificatore, "_passaggio_risponde", lambda d, p: None)
    monkeypatch.setattr(
        store, "get_chat_integration_by_channel", lambda *a: {"library_id": library_id, "created_by": "alice"}
    )

    testo = asyncio.run(chat_webhooks._resolve_answer_text(store, "telegram", "c1", DOMANDA))

    assert testo.startswith("⚠️ Risposta non controllata")
    assert "spese.md" in testo


def test_a_refusal_names_where_to_look_without_becoming_an_answer(biblioteca, monkeypatch):
    store, library_id, accendi = biblioteca
    accendi(EVIDENCE_VERIFIER_ENABLED=True)
    monkeypatch.setattr(verificatore, "_passaggio_risponde", lambda d, p: False)

    risposta = _rispondi(store, library_id, stream=False)

    avviso = risposta["meta"]["notices"][0]["text"]
    assert risposta["status"] == "abstained"
    assert risposta["citations"] == []
    assert "spese.md (Sezione: Scadenze)" in avviso
    assert "quinto giorno" not in avviso + risposta["answer"]
    assert "Nessun passaggio" not in risposta["evidence"]["reason"]


def test_a_refusal_never_names_a_document_the_reader_cannot_open(biblioteca, monkeypatch):
    store, library_id, accendi = biblioteca
    accendi(EVIDENCE_VERIFIER_ENABLED=True)
    monkeypatch.setattr(verificatore, "_passaggio_risponde", lambda d, p: False)
    riservato = store.add_document(
        library_id,
        "stipendi.md",
        "text/markdown",
        b"y",
        "y/stipendi.md",
        chunks=[("La nota spese dei dirigenti va consegnata entro il mese.", "Sezione: Dirigenti")],
    )
    store.set_document_acl(library_id, riservato["id"], ["bob"])
    store.set_library_member(library_id, "carla", "viewer")

    carla = {"username": "carla", "role": "viewer"}
    risposta = ask._answer_question(store, library_id, DOMANDA, 3, carla)
    di_alice = ask._answer_question(store, library_id, DOMANDA, 3, ALICE)

    assert "stipendi.md" in json.dumps(di_alice)
    assert "spese.md" in json.dumps(risposta)
    assert "stipendi.md" not in json.dumps(risposta)
