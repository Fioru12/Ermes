"""Documenti conservati ma fuori dalle risposte (voce C-09 del catalogo)."""

import pytest
from fastapi.testclient import TestClient

from api import app
from api.libraries import _verify_api_key, get_library_store
from config import cfg
from core.library_pack import export_library_pack, import_library_pack
from core.library_store import LibraryStore
from core.library_studio import raccogli_passaggi
from core.storage_provider import get_storage_provider
from core.tabular_router import enrich_with_tabular_evidence
from tests.library_api_cfg import LIBRARIES_CFG_TARGETS

OWNER = {"username": "owner", "role": "editor"}
DOMANDA = "Entro quando si chiedono le ferie?"


def _doc(store, library_id, name, testo="Le ferie si chiedono entro trenta giorni.", content=None):
    return store.add_document(
        library_id, name, "text/markdown", content or name.encode(), f"x/{name}", chunks=[(testo, "Sezione: Ferie")]
    )


def _nomi(risultati):
    return {r["filename"] for r in risultati}


@pytest.fixture
def archivio(tmp_path):
    store = LibraryStore(tmp_path / "ermes.sqlite3")
    library_id = store.create_library("Personale", "", "private", owner_id="owner")["id"]
    vecchia = _doc(store, library_id, "ferie-2019.md")["id"]
    _doc(store, library_id, "ferie-2026.md")
    return store, library_id, vecchia


def test_an_excluded_document_stops_answering_at_once_and_can_come_back(archivio):
    store, library_id, vecchia = archivio
    # La prima ricerca riempie la cache: l'esclusione deve svuotarla.
    assert _nomi(store.search_with_profile(library_id, DOMANDA, actor=OWNER)[0]) == {"ferie-2019.md", "ferie-2026.md"}

    store.set_excluded(library_id, vecchia, True)
    assert _nomi(store.search_with_profile(library_id, DOMANDA, actor=OWNER)[0]) == {"ferie-2026.md"}
    assert _nomi(store.search_federated(DOMANDA, actor=OWNER)[0]) == {"ferie-2026.md"}
    # Resta in archivio e si puo' ancora cercare dentro di lui.
    assert _nomi(store.list_documents(library_id, OWNER)) == {"ferie-2019.md", "ferie-2026.md"}
    dentro, _ = store.search_with_profile(library_id, DOMANDA, actor=OWNER, include_excluded=True)
    assert "ferie-2019.md" in _nomi(dentro)
    # La ricerca dentro il documento non deve sporcare la cache delle risposte.
    assert _nomi(store.search_with_profile(library_id, DOMANDA, actor=OWNER)[0]) == {"ferie-2026.md"}

    store.set_excluded(library_id, vecchia, False)
    assert "ferie-2019.md" in _nomi(store.search_with_profile(library_id, DOMANDA, actor=OWNER)[0])


def test_semantic_search_does_not_bring_it_back(archivio, monkeypatch):
    store, library_id, vecchia = archivio
    for documento in store.list_documents(library_id):
        store.store_chunk_embeddings(library_id, documento["id"], [[1.0, 0.0]], cfg.EMBED_MODEL_ID)
    monkeypatch.setattr("core.library_store.search.embed_texts", lambda testi: [[1.0, 0.0] for _ in testi])
    store.set_excluded(library_id, vecchia, True)

    trovati, profilo = store.search_with_profile(library_id, "vacanze estive", actor=OWNER)

    assert profilo["semantic_used"] and _nomi(trovati) == {"ferie-2026.md"}


def test_a_new_version_stays_excluded(archivio):
    store, library_id, vecchia = archivio
    store.set_excluded(library_id, vecchia, True)

    nuova = _doc(store, library_id, "ferie-2019.md", content=b"corretta")

    assert nuova["id"] == vecchia
    assert _nomi(store.search_with_profile(library_id, DOMANDA, actor=OWNER)[0]) == {"ferie-2026.md"}


@pytest.mark.parametrize("motivo", ["escluso", "tolto dalla conservazione"])
def test_studio_and_table_questions_do_not_use_it(tmp_path, monkeypatch, motivo):
    """Leggono i documenti senza passare dalla ricerca."""
    monkeypatch.setattr("core.storage_provider.cfg", cfg.replace(BASE_DIR=str(tmp_path)))
    store = LibraryStore(tmp_path / "ermes.sqlite3")
    library_id = store.create_library("Vendite", "", "private", owner_id="owner")["id"]
    csv = b"regione,importo\nNord,10\nSud,20\n"
    get_storage_provider().save("x/vendite.csv", csv)
    documento = _doc(store, library_id, "vendite.csv", "Nord 10", content=csv)["id"]
    domanda = "Qual e' il totale degli importi per regione nella tabella?"
    assert enrich_with_tabular_evidence(library_id, domanda, store, OWNER), "la prova non prova niente"
    assert raccogli_passaggi(store, library_id, OWNER)

    if motivo == "escluso":
        store.set_excluded(library_id, documento, True)
    else:
        with store._connection() as connection:
            connection.execute("UPDATE documents SET status = 'soft_deleted' WHERE id = ?", (documento,))

    assert enrich_with_tabular_evidence(library_id, domanda, store, OWNER) == []
    assert raccogli_passaggi(store, library_id, OWNER) == []


def test_an_exported_library_keeps_the_choice(archivio, tmp_path):
    store, library_id, vecchia = archivio
    store.set_excluded(library_id, vecchia, True)
    pacchetto = export_library_pack(store, library_id, tmp_path / "storage", tmp_path / "p.ermes", OWNER)

    altrove = LibraryStore(tmp_path / "altro.sqlite3")
    copia = import_library_pack(altrove, pacchetto, tmp_path / "storage2", owner_id="owner")

    assert {d["filename"]: bool(d["excluded"]) for d in altrove.list_documents(copia["id"])} == {
        "ferie-2019.md": True,
        "ferie-2026.md": False,
    }


def test_only_who_can_edit_the_library_decides(archivio, tmp_path, monkeypatch):
    store, library_id, vecchia = archivio
    test_cfg = cfg.replace(BASE_DIR=str(tmp_path), API_KEY="")
    for target in LIBRARIES_CFG_TARGETS:
        monkeypatch.setattr(target, test_cfg)
    store.set_library_member(library_id, "bob", "viewer")
    url = f"/api/libraries/{library_id}/documents/{vecchia}/excluded"
    app.dependency_overrides[get_library_store] = lambda: store
    try:
        client = TestClient(app)
        app.dependency_overrides[_verify_api_key] = lambda: {"username": "bob", "role": "editor"}
        assert client.put(url, json={"excluded": True}).status_code == 404
        assert not store.get_document(library_id, vecchia)["excluded"]

        app.dependency_overrides[_verify_api_key] = lambda: OWNER
        assert client.put(url, json={"excluded": True}).json() == {"id": vecchia, "excluded": True}
        assert store.get_document(library_id, vecchia)["excluded"]
        # Chi apre il documento e cerca li' dentro lo trova ancora.
        dentro = client.get(f"/api/libraries/{library_id}/documents/{vecchia}/search", params={"q": "ferie"})
        assert dentro.status_code == 200 and dentro.json()["items"]
    finally:
        app.dependency_overrides.clear()
