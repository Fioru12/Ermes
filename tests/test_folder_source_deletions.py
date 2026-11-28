"""File cancellati dalle cartelle registrate come fonti (passo 1.8 del piano).

Le fonti (core/folder_importer.py, anche dal Folder Watcher) importavano i
file nuovi ma non toglievano quelli spariti dalla cartella: un documento
riservato cancellato dal NAS restava cercabile. E' lo stesso problema
corretto per i connettori (voce C-22 del catalogo), con la stessa logica:
ogni documento e' collegato al suo file d'origine, e si toglie solo quando
la cartella e' stata elencata tutta.
"""

from __future__ import annotations

import pytest

from config import cfg
from core.folder_importer import scan_import_source
from core.library_store import LibraryStore


@pytest.fixture
def fonte(tmp_path, monkeypatch):
    monkeypatch.setattr(cfg, "FOLDER_SOURCES_INHERIT_PERMISSIONS", False)
    store = LibraryStore(tmp_path / "ermes.sqlite3")
    library = store.create_library("Ufficio", "", "private", owner_id="owner")
    cartella = tmp_path / "nas"
    cartella.mkdir()
    source = store.add_import_source(library["id"], str(cartella), created_by="owner")
    storage = tmp_path / "storage"
    return store, library["id"], cartella, source, storage


def _nomi(store, library_id):
    return {d["filename"] for d in store.list_documents(library_id)}


def test_a_file_deleted_from_the_folder_disappears_from_ermes(fonte):
    store, library_id, cartella, source, storage = fonte
    (cartella / "pubblico.txt").write_text("Orari della mensa", encoding="utf-8")
    (cartella / "riservato.txt").write_text("Stipendi della direzione", encoding="utf-8")
    scan_import_source(store, library_id, source, str(storage))
    assert _nomi(store, library_id) == {"pubblico.txt", "riservato.txt"}
    originali = {p.name for p in (storage / library_id).iterdir()}
    assert any("riservato" in nome for nome in originali)

    (cartella / "riservato.txt").unlink()
    risultato = scan_import_source(store, library_id, source, str(storage))

    assert _nomi(store, library_id) == {"pubblico.txt"}
    assert risultato["removed"] == ["riservato.txt"]
    # Anche la copia dell'originale nello storage di Ermes sparisce.
    assert not any("riservato" in p.name for p in (storage / library_id).iterdir())


def test_a_renamed_file_does_not_leave_the_old_copy(fonte):
    store, library_id, cartella, source, storage = fonte
    (cartella / "bozza.txt").write_text("Procedura acquisti", encoding="utf-8")
    scan_import_source(store, library_id, source, str(storage))

    (cartella / "bozza.txt").rename(cartella / "definitiva.txt")
    scan_import_source(store, library_id, source, str(storage))

    assert _nomi(store, library_id) == {"definitiva.txt"}


def test_nothing_is_removed_when_the_folder_is_unreachable(fonte):
    store, library_id, cartella, source, storage = fonte
    (cartella / "regolamento.txt").write_text("Regolamento", encoding="utf-8")
    scan_import_source(store, library_id, source, str(storage))

    (cartella / "regolamento.txt").unlink()
    cartella.rmdir()
    scan_import_source(store, library_id, source, str(storage))

    assert _nomi(store, library_id) == {"regolamento.txt"}


def test_a_file_that_cannot_be_read_is_not_removed(fonte, monkeypatch):
    """Un file troppo grande, vuoto o illeggibile c'e' ancora: non va tolto."""
    store, library_id, cartella, source, storage = fonte
    file = cartella / "manuale.txt"
    file.write_text("Manuale operativo", encoding="utf-8")
    scan_import_source(store, library_id, source, str(storage))

    file.write_text("", encoding="utf-8")  # ora risulta "File vuoto"
    risultato = scan_import_source(store, library_id, source, str(storage))

    assert [f["file"] for f in risultato["failed"]] == ["manuale.txt"]
    assert _nomi(store, library_id) == {"manuale.txt"}


def test_a_manual_upload_is_never_removed(fonte):
    store, library_id, cartella, source, storage = fonte
    store.add_document(
        library_id=library_id,
        filename="caricato.txt",
        media_type="text/plain",
        content=b"Caricato a mano",
        storage_path=f"{library_id}/manuale.txt",
        status="ready",
        chunks=[("Caricato a mano", "Pagina 1")],
    )
    (cartella / "altro.txt").write_text("Dalla cartella", encoding="utf-8")
    scan_import_source(store, library_id, source, str(storage))
    (cartella / "altro.txt").unlink()
    scan_import_source(store, library_id, source, str(storage))

    assert _nomi(store, library_id) == {"caricato.txt"}


def test_two_sources_in_the_same_library_do_not_remove_each_other(fonte, tmp_path):
    store, library_id, cartella, source, storage = fonte
    seconda = tmp_path / "nas2"
    seconda.mkdir()
    seconda_fonte = store.add_import_source(library_id, str(seconda), created_by="owner")
    (cartella / "uno.txt").write_text("Primo archivio", encoding="utf-8")
    (seconda / "due.txt").write_text("Secondo archivio", encoding="utf-8")

    scan_import_source(store, library_id, source, str(storage))
    scan_import_source(store, library_id, seconda_fonte, str(storage))
    scan_import_source(store, library_id, source, str(storage))

    assert _nomi(store, library_id) == {"uno.txt", "due.txt"}
