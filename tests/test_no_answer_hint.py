"""Il consiglio di ogni biblioteca quando la risposta non c'e' (voce C-12 del catalogo)."""

import pytest
from fastapi.testclient import TestClient

from api import app
from api.libraries import _verify_api_key, get_library_store
from config import cfg
from core.library_pack import export_library_pack, import_library_pack
from core.library_store import LibraryStore
from tests.library_api_cfg import LIBRARIES_CFG_TARGETS

OWNER = {"username": "owner", "role": "editor"}
CONSIGLIO = "Scrivi all'ufficio del personale."


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    test_cfg = cfg.replace(BASE_DIR=str(tmp_path), API_KEY="")
    for target in LIBRARIES_CFG_TARGETS:
        monkeypatch.setattr(target, test_cfg)
    store = LibraryStore(tmp_path / "ermes.sqlite3")
    library_id = store.create_library("Personale", "", "private", owner_id="owner")["id"]
    app.dependency_overrides[get_library_store] = lambda: store
    app.dependency_overrides[_verify_api_key] = lambda: OWNER
    yield store, library_id, TestClient(app)
    app.dependency_overrides.clear()


def _chiedi(client, library_id):
    risposta = client.post(f"/api/libraries/{library_id}/ask", json={"question": "Quanto costa il parcheggio?"}).json()
    assert risposta["citations"] == []
    return risposta["answer"]


def test_the_library_says_whom_to_ask_and_still_says_it_does_not_know(ambiente):
    _store, library_id, client = ambiente
    predefinita = _chiedi(client, library_id)

    url = f"/api/libraries/{library_id}/no-answer-hint"
    assert client.put(url, json={"hint": f"  {CONSIGLIO} "}).json()["no_answer_hint"] == CONSIGLIO
    assert _chiedi(client, library_id) == f"Non ho trovato evidenza sufficiente nella biblioteca selezionata. {CONSIGLIO}"

    assert client.put(url, json={"hint": ""}).status_code == 200
    assert _chiedi(client, library_id) == predefinita


def test_only_who_can_edit_the_library_changes_it(ambiente):
    store, library_id, client = ambiente
    url = f"/api/libraries/{library_id}/no-answer-hint"
    assert client.put(url, json={"hint": "x" * 501}).status_code == 422
    store.set_library_member(library_id, "bob", "viewer")
    app.dependency_overrides[_verify_api_key] = lambda: {"username": "bob", "role": "editor"}

    assert client.put(url, json={"hint": CONSIGLIO}).status_code == 404
    assert store.get_library(library_id)["no_answer_hint"] == ""


def test_the_hint_travels_with_the_library(ambiente, tmp_path):
    store, library_id, _client = ambiente
    store.set_no_answer_hint(library_id, CONSIGLIO)
    pacchetto = export_library_pack(store, library_id, tmp_path / "storage", tmp_path / "p.ermes", OWNER)

    altrove = LibraryStore(tmp_path / "altrove.sqlite3")
    copia = import_library_pack(altrove, pacchetto, tmp_path / "storage2", owner_id="owner")

    nuova = copia.get("id") or copia.get("library_id") or copia["library"]["id"]
    assert altrove.get_library(nuova)["no_answer_hint"] == CONSIGLIO
