"""Sincronizzazioni che non perdono file e dicono cosa non hanno importato.

Le origini web sono simulate a livello HTTP: gira il codice vero dei
connettori, della sincronizzazione e del database.
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx
import pytest

import config

from core.connector_ingest import sync_connector
from core.connector_scheduler import ConnectorScheduleStore, run_schedule_sync
from core.connectors.base import ConnectorFetchError
from core.connectors.confluence import ConfluenceConnector
from core.connectors.google_drive import GoogleDriveConnector
from core.connectors.local_folder import LocalFolderConnector
from core.connectors.microsoft_graph import MicrosoftGraphConnector
from core.connectors.webdav import WebDAVConnector
from core.library_store import LibraryStore


class _Storage:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def save(self, path: str, content: bytes) -> None:
        self.files[path] = content

    def delete(self, path: str) -> None:
        self.files.pop(path, None)


@pytest.fixture
def biblioteca(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("core.connector_ingest._known_usernames", dict)
    store = LibraryStore(tmp_path / "ermes.sqlite3")
    return store, store.create_library("Ufficio", "", "private", owner_id="owner")["id"]


@pytest.fixture
def attese(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Le attese fra un tentativo e l'altro, senza aspettare davvero."""
    fatte: list[float] = []
    monkeypatch.setattr("core.connectors.listing.time.sleep", fatte.append)
    return fatte


def _rete(monkeypatch, gestore) -> None:
    vero = httpx.Client

    def fabbrica(*args, **kwargs):
        kwargs.pop("verify", None)
        return vero(*args, transport=httpx.MockTransport(gestore), **kwargs)

    monkeypatch.setattr(httpx, "Client", fabbrica)


def _sincronizza(store, library_id, connettore, **opzioni):
    return sync_connector(store, library_id, connettore, _Storage(), actor="prova", **opzioni)


def _nomi(store, library_id) -> set[str]:
    return {d["filename"] for d in store.list_documents(library_id)}


# ============================================================
# Microsoft 365
# ============================================================


class _Graph:
    """Un drive con sottocartelle, due pagine di elenco e guasti a comando."""

    def __init__(self) -> None:
        self.files = {
            "1": ("contratto.txt", "Il contratto dura due anni.", "v1"),
            "2": ("ferie.txt", "Le ferie si chiedono entro maggio.", "v1"),
            "3": ("listino.txt", "Il listino vale fino a giugno.", "v1"),
        }
        self.folders = {"root": ["1", "HR", "1b"], "HR": ["2", "3"]}
        self.guasti: dict[str, list[int]] = {}
        self.scaricati: list[str] = []
        self.permessi: dict[str, list[dict]] = {}

    def _item(self, item_id: str) -> dict:
        if item_id in self.folders:
            return {"id": item_id, "name": item_id, "folder": {}}
        nome, _testo, versione = self.files[item_id]
        return {"id": item_id, "name": nome, "file": {"mimeType": "text/plain"}, "eTag": versione, "size": 10}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if "oauth2" in path:
            return httpx.Response(200, json={"access_token": "t"})
        parti = path.split("/")
        chiave = parti[-2] if parti[-1] in {"content", "children", "permissions"} else parti[-1]
        guasti = self.guasti.get(f"{chiave}/{parti[-1]}")
        if guasti:
            return httpx.Response(guasti.pop(0), headers={"Retry-After": "7"}, text="occupato")
        if parti[-1] == "children":
            cartella = {"root:": "root", "HR:": "HR"}.get(chiave, chiave)
            figli = [i for i in self.folders[cartella] if i in self.files or i in self.folders]
            # Un elemento per pagina: chi legge solo la prima ne perde.
            pagina = int(request.url.params.get("pagina", 0))
            corpo = {"value": [self._item(i) for i in figli[pagina : pagina + 1]]}
            if pagina + 1 < len(figli):
                corpo["@odata.nextLink"] = f"https://graph.microsoft.com{path}?pagina={pagina + 1}"
            return httpx.Response(200, json=corpo)
        if parti[-1] == "permissions":
            return httpx.Response(200, json={"value": self.permessi.get(chiave, [{"link": {"scope": "organization"}}])})
        if parti[-1] == "content":
            self.scaricati.append(chiave)
            return httpx.Response(200, content=self.files[chiave][1].encode())
        if parti[-1] == "delta":
            return httpx.Response(
                200,
                json={
                    "value": [self._item(i) for i in self.files],
                    "@odata.deltaLink": "https://graph.microsoft.com/v1.0/drives/d/root/delta?token=nuovo",
                },
            )
        return httpx.Response(404)


def _microsoft(**extra) -> MicrosoftGraphConnector:
    return MicrosoftGraphConnector(
        {"tenant_id": "t", "client_id": "c", "client_secret": "s", "drive_id": "d", "folder_path": "/", **extra}
    )


def test_microsoft_365_reads_subfolders_and_every_page(biblioteca, monkeypatch):
    """Prima leggeva solo la prima pagina della cartella principale."""
    _rete(monkeypatch, _Graph())

    esito = _sincronizza(*biblioteca, _microsoft())

    assert _nomi(*biblioteca) == {"contratto.txt", "ferie.txt", "listino.txt"}
    assert (esito.imported, esito.errors) == (3, [])


def test_microsoft_365_imports_only_the_chosen_folder(biblioteca, monkeypatch):
    """La cartella scritta nella pagina Collegamenti veniva ignorata."""
    _rete(monkeypatch, _Graph())

    _sincronizza(*biblioteca, _microsoft(folder_path="/HR"))
    assert _nomi(*biblioteca) == {"ferie.txt", "listino.txt"}

    # Anche la sincronizzazione incrementale resta dentro la cartella.
    _sincronizza(*biblioteca, _microsoft(folder_path="/HR"), incremental=True, delta_token="x")
    assert _nomi(*biblioteca) == {"ferie.txt", "listino.txt"}


def test_too_many_requests_waits_as_asked_and_then_succeeds(biblioteca, monkeypatch, attese):
    graph = _Graph()
    graph.guasti = {"2/content": [429, 503]}
    _rete(monkeypatch, graph)

    esito = _sincronizza(*biblioteca, _microsoft())

    assert attese == [7.0, 7.0]
    assert "ferie.txt" in _nomi(*biblioteca) and esito.errors == []


def test_the_bookmark_does_not_move_past_a_file_that_was_not_downloaded(biblioteca, monkeypatch, attese):
    """Avanzando, quel file non sarebbe mai piu' stato proposto."""
    graph = _Graph()
    graph.guasti = {"2/content": [429] * 5}
    _rete(monkeypatch, graph)

    esito = _sincronizza(*biblioteca, _microsoft(), incremental=True, delta_token="vecchio")
    assert esito.next_delta_token == "vecchio"
    assert "ferie.txt" in esito.errors[0]
    assert _nomi(*biblioteca) == {"contratto.txt", "listino.txt"}

    esito = _sincronizza(*biblioteca, _microsoft(), incremental=True, delta_token="vecchio")
    assert "token=nuovo" in esito.next_delta_token
    assert "ferie.txt" in _nomi(*biblioteca)


def test_a_permanently_refused_file_does_not_block_the_others(biblioteca, monkeypatch):
    graph = _Graph()
    graph.guasti = {"2/content": [403]}
    _rete(monkeypatch, graph)

    esito = _sincronizza(*biblioteca, _microsoft(), incremental=True, delta_token="vecchio")

    assert "token=nuovo" in esito.next_delta_token
    assert len(esito.errors) == 1 and "HTTP 403" in esito.errors[0]


def test_unchanged_files_are_not_downloaded_again_but_their_permissions_are_reread(biblioteca, monkeypatch):
    store, library_id = biblioteca
    graph = _Graph()
    _rete(monkeypatch, graph)
    _sincronizza(store, library_id, _microsoft())
    graph.scaricati.clear()

    graph.files["1"] = ("contratto.txt", "Il contratto dura tre anni.", "v2")
    graph.permessi["2"] = [{"grantedToV2": {"user": {"email": "anna@azienda.example"}}}]
    esito = _sincronizza(store, library_id, _microsoft())

    assert graph.scaricati == ["1"]
    assert (esito.imported, esito.duplicates) == (1, 2)
    ferie = next(d for d in store.list_documents(library_id) if d["filename"] == "ferie.txt")
    assert [r["username"] for r in store.list_document_acl(library_id, ferie["id"])] == ["anna@azienda.example"]


@pytest.mark.parametrize("incrementale", [False, True])
def test_a_revoked_access_is_applied_even_if_the_new_content_cannot_be_downloaded(
    biblioteca, monkeypatch, incrementale
):
    store, library_id = biblioteca
    graph = _Graph()
    _rete(monkeypatch, graph)
    _sincronizza(store, library_id, _microsoft())

    graph.files["2"] = ("ferie.txt", "Versione nuova.", "v2")
    graph.permessi["2"] = [{"grantedToV2": {"user": {"email": "anna@azienda.example"}}}]
    graph.guasti = {"2/content": [403]}
    esito = _sincronizza(store, library_id, _microsoft(), incremental=incrementale, delta_token="x")

    assert "ferie.txt" in esito.errors[0]
    ferie = next(d for d in store.list_documents(library_id) if d["filename"] == "ferie.txt")
    assert [r["username"] for r in store.list_document_acl(library_id, ferie["id"])] == ["anna@azienda.example"]


@pytest.mark.parametrize("guasto", ["virus", "antivirus spento"])
def test_a_revoked_access_is_applied_even_if_the_antivirus_stops_the_new_content(biblioteca, monkeypatch, guasto):
    from core.antivirus import AntivirusScanError, ScanResult

    store, library_id = biblioteca
    graph = _Graph()
    _rete(monkeypatch, graph)
    _sincronizza(store, library_id, _microsoft())

    def antivirus(content, filename="", actor=""):
        if guasto == "virus":
            return ScanResult(is_clean=False, virus_name="Prova", details="")
        raise AntivirusScanError("spento")

    monkeypatch.setattr("core.antivirus.scan_document", antivirus)
    graph.files["2"] = ("ferie.txt", "Versione nuova.", "v2")
    graph.permessi["2"] = [{"grantedToV2": {"user": {"email": "anna@azienda.example"}}}]
    esito = _sincronizza(store, library_id, _microsoft())

    assert "ferie.txt" in esito.errors[0]
    ferie = next(d for d in store.list_documents(library_id) if d["filename"] == "ferie.txt")
    assert [r["username"] for r in store.list_document_acl(library_id, ferie["id"])] == ["anna@azienda.example"]


def test_a_file_removed_by_hand_from_ermes_comes_back_with_the_next_sync(biblioteca, monkeypatch):
    """Come prima di ricordare le versioni: il file all'origine c'e' ancora."""
    store, library_id = biblioteca
    _rete(monkeypatch, _Graph())
    _sincronizza(store, library_id, _microsoft())
    store.delete_document(library_id, store.list_documents(library_id)[0]["id"])

    _sincronizza(store, library_id, _microsoft())

    assert len(_nomi(store, library_id)) == 3


def test_microsoft_365_files_deleted_at_the_origin_disappear(biblioteca, monkeypatch):
    graph = _Graph()
    _rete(monkeypatch, graph)
    _sincronizza(*biblioteca, _microsoft())
    del graph.files["3"]

    assert _sincronizza(*biblioteca, _microsoft()).deleted == 1
    assert _nomi(*biblioteca) == {"contratto.txt", "ferie.txt"}


def test_nothing_is_deleted_when_a_subfolder_cannot_be_read(biblioteca, monkeypatch):
    graph = _Graph()
    _rete(monkeypatch, graph)
    _sincronizza(*biblioteca, _microsoft())
    graph.guasti = {"HR/children": [403]}

    esito = _sincronizza(*biblioteca, _microsoft())

    assert esito.deleted == 0 and "HTTP 403" in esito.errors[0]
    assert len(_nomi(*biblioteca)) == 3


def test_documents_linked_by_an_older_version_are_recognised(biblioteca, monkeypatch):
    """La chiave dell'origine ora comprende drive e cartella."""
    store, library_id = biblioteca
    graph = _Graph()
    _rete(monkeypatch, graph)
    _sincronizza(store, library_id, _microsoft())
    with store._connection() as connection:
        connection.execute("UPDATE connector_documents SET source_key = 'MicrosoftGraphConnector', remote_version = ''")

    graph.files["1"] = ("contratto-nuovo.txt", "Il contratto dura tre anni.", "v2")
    _sincronizza(store, library_id, _microsoft())

    assert _nomi(store, library_id) == {"contratto-nuovo.txt", "ferie.txt", "listino.txt"}


def test_an_expired_access_is_reported_and_not_called_a_success(biblioteca, monkeypatch, tmp_path):
    store, library_id = biblioteca

    def rifiuta(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "expired"})

    _rete(monkeypatch, rifiuta)
    monkeypatch.setattr("core.storage_provider.get_storage_provider", _Storage)
    sched_store = ConnectorScheduleStore(db_path=tmp_path / "schedules.db")
    monkeypatch.setattr("core.connector_scheduler.get_schedule_store", lambda: sched_store)
    schedule = sched_store.create_schedule(
        name="Drive", connector_type="google_drive", config={"access_token": "x"}, target_library_id=library_id
    )

    with pytest.raises(ConnectorFetchError):
        run_schedule_sync(schedule.id, store=store)

    salvato = sched_store.get_schedule(schedule.id)
    assert salvato.last_status == "error" and "401" in salvato.last_error


# ============================================================
# Google Drive
# ============================================================


def _drive(request: httpx.Request) -> httpx.Response:
    path, q = request.url.path, request.url.params.get("q", "")
    documento = "application/vnd.google-apps.document"
    if path.endswith("/permissions"):
        return httpx.Response(200, json={"permissions": [{"type": "domain"}]})
    if path.endswith("/export"):
        # Un .docx vero, come lo produce l'esportazione.
        return httpx.Response(200, content=_docx("Le trasferte si autorizzano prima della partenza."))
    if request.url.params.get("alt") == "media":
        if path.endswith("/doc"):
            return httpx.Response(403, json={"error": {"message": "Only files with binary content"}})
        return httpx.Response(200, content=b"Testo del file.")
    if "'cartella' in parents" in q:
        return httpx.Response(
            200,
            json={
                "files": [
                    {"id": "sotto", "name": "Sotto", "mimeType": "application/vnd.google-apps.folder"},
                    {"id": "doc", "name": "Trasferte", "mimeType": documento, "modifiedTime": "2026"},
                    {"id": "modulo", "name": "Sondaggio", "mimeType": "application/vnd.google-apps.form"},
                ]
            },
        )
    if "'sotto' in parents" in q:
        return httpx.Response(200, json={"files": [{"id": "nota", "name": "Nota", "mimeType": "text/plain"}]})
    return httpx.Response(404)


def _docx(testo: str) -> bytes:
    import io

    from docx import Document

    documento = Document()
    documento.add_paragraph(testo)
    uscita = io.BytesIO()
    documento.save(uscita)
    return uscita.getvalue()


def test_google_docs_are_exported_and_subfolders_are_read(biblioteca, monkeypatch):
    """I documenti nati in Google non si scaricano come file: mancavano tutti."""
    store, library_id = biblioteca
    _rete(monkeypatch, _drive)

    esito = _sincronizza(store, library_id, GoogleDriveConnector({"access_token": "t", "folder_id": "cartella"}))

    assert esito.errors == []
    assert _nomi(store, library_id) == {"Trasferte.docx", "Nota.txt"}
    trovati = store.search_documents(library_id, "autorizzare le trasferte")
    assert trovati[0]["filename"] == "Trasferte.docx"


def test_google_says_too_many_requests_also_with_403(monkeypatch, attese):
    risposte = [
        httpx.Response(403, json={"error": {"errors": [{"reason": "userRateLimitExceeded"}]}}),
        httpx.Response(200, json={"user": {"emailAddress": "a@b.example"}}),
    ]
    _rete(monkeypatch, lambda request: risposte.pop(0))

    ok, _messaggio = GoogleDriveConnector({"access_token": "t"}).test_connection()

    assert ok and len(attese) == 1


def test_a_folder_id_cannot_change_the_drive_query():
    with pytest.raises(ValueError):
        GoogleDriveConnector({"access_token": "t", "folder_id": "x' or trashed = true or 'a"})


# ============================================================
# Confluence
# ============================================================


def test_an_interrupted_confluence_listing_keeps_the_bookmark_and_deletes_nothing(biblioteca, monkeypatch, attese):
    store, library_id = biblioteca
    rotta = {"si": False}

    def confluence(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("start"):
            if rotta["si"]:
                return httpx.Response(500, text="errore")
            return httpx.Response(200, json={"results": [_pagina("2", "Rimborsi")], "_links": {}})
        return httpx.Response(200, json={"results": [_pagina("1", "Ferie")], "_links": {"next": "/altre?start=1"}})

    _rete(monkeypatch, confluence)
    connettore = ConfluenceConnector(
        {"base_url": "https://wiki.example", "username": "u", "api_token": "t", "space_key": "HR"}
    )
    _sincronizza(store, library_id, connettore)
    assert _nomi(store, library_id) == {"Ferie.html", "Rimborsi.html"}

    rotta["si"] = True
    esito = _sincronizza(store, library_id, connettore)
    assert esito.deleted == 0 and len(esito.errors) == 1
    assert connettore.fetch_delta("2026-12-01 10:00").next_delta_token == "2026-12-01 10:00"


def _pagina(numero: str, titolo: str) -> dict:
    return {"id": numero, "title": titolo, "body": {"storage": {"value": f"<p>{titolo} del personale</p>"}}}


# ============================================================
# WebDAV e cartelle
# ============================================================


def test_webdav_reads_subfolders_and_never_leaves_the_server(biblioteca, monkeypatch):
    def voce(href: str, cartella: bool = False) -> str:
        tipo = "<d:resourcetype><d:collection/></d:resourcetype>" if cartella else "<d:resourcetype/>"
        return f"<d:response><d:href>{href}</d:href><d:propstat><d:prop>{tipo}</d:prop></d:propstat></d:response>"

    cartelle = {
        "/dav/": voce("/dav/", True) + voce("/dav/Uffici%20Nord/", True) + voce("https://altrove.example/dav/spia.txt"),
        "/dav/Uffici Nord/": voce("/dav/Uffici%20Nord/", True) + voce("/dav/Uffici%20Nord/orari%231.txt"),
    }
    visti: list[str] = []

    def server(request: httpx.Request) -> httpx.Response:
        visti.append(request.url.host)
        if request.method == "PROPFIND":
            corpo = f'<d:multistatus xmlns:d="DAV:">{cartelle[request.url.path]}</d:multistatus>'
            return httpx.Response(207, text=corpo)
        return httpx.Response(200 if request.url.path.endswith("orari#1.txt") else 404, content=b"Orari 8-17")

    _rete(monkeypatch, server)
    connettore = WebDAVConnector({"base_url": "https://nas.example/dav/", "username": "u", "password": "p"})

    esito = _sincronizza(*biblioteca, connettore)

    assert esito.errors == [] and _nomi(*biblioteca) == {"orari#1.txt"}
    assert set(visti) == {"nas.example"}


def _cartella(percorso: Path, **extra) -> LocalFolderConnector:
    return LocalFolderConnector({"folder_path": str(percorso), "inherit_permissions": False, **extra})


def test_a_folder_with_more_than_200_files_is_imported_whole(biblioteca, tmp_path):
    """Si fermava ai primi 200, sempre gli stessi, senza dirlo."""
    nas = tmp_path / "nas"
    nas.mkdir()
    for numero in range(230):
        (nas / f"{numero}.txt").write_text(f"Procedura numero {numero}", encoding="utf-8")

    assert _sincronizza(*biblioteca, _cartella(nas)).imported == 230
    limitata = _sincronizza(*biblioteca, _cartella(nas, max_files=50))
    assert limitata.deleted == 0 and "180 non importati" in limitata.errors[0]


def test_an_interrupted_sync_resumes_where_it_stopped(biblioteca, tmp_path, monkeypatch):
    nas = tmp_path / "nas"
    nas.mkdir()
    for numero in range(6):
        (nas / f"{numero}.txt").write_text(f"Procedura numero {numero}", encoding="utf-8")
    letti: list[str] = []
    vero = LocalFolderConnector._download

    def spento_al_quarto(self, file):
        if len(letti) == 3:
            raise KeyboardInterrupt  # il processo si ferma
        letti.append(file.name)
        return vero(self, file)

    monkeypatch.setattr(LocalFolderConnector, "_download", spento_al_quarto)
    with pytest.raises(KeyboardInterrupt):
        _sincronizza(*biblioteca, _cartella(nas))
    assert len(_nomi(*biblioteca)) == 3

    ripresi: list[str] = []
    monkeypatch.setattr(LocalFolderConnector, "_download", lambda self, f: ripresi.append(f.name) or vero(self, f))
    _sincronizza(*biblioteca, _cartella(nas))

    assert len(_nomi(*biblioteca)) == 6
    assert set(ripresi).isdisjoint(letti) and len(ripresi) == 3


def test_an_unreadable_subfolder_does_not_delete_its_documents(biblioteca, tmp_path, monkeypatch):
    """rglob la saltava in silenzio e i suoi documenti risultavano cancellati."""
    nas = tmp_path / "nas"
    (nas / "riservata").mkdir(parents=True)
    (nas / "riservata" / "stipendi.txt").write_text("Stipendi", encoding="utf-8")
    (nas / "orari.txt").write_text("Orari", encoding="utf-8")
    _sincronizza(*biblioteca, _cartella(nas))
    vero = os.scandir

    def negato(percorso):
        if str(percorso).endswith("riservata"):
            raise PermissionError(13, "Accesso negato", str(percorso))
        return vero(percorso)

    monkeypatch.setattr(os, "scandir", negato)
    esito = _sincronizza(*biblioteca, _cartella(nas))

    assert esito.deleted == 0 and "Accesso negato" in esito.errors[0]
    assert _nomi(*biblioteca) == {"orari.txt", "stipendi.txt"}


def test_one_broken_file_does_not_stop_the_scheduled_sync(biblioteca, tmp_path, monkeypatch):
    store, library_id = biblioteca
    nas = tmp_path / "nas"
    nas.mkdir()
    (nas / "a-rotto.docx").write_bytes(b"non e' un docx")
    (nas / "b-buono.txt").write_text("Orari degli uffici", encoding="utf-8")
    monkeypatch.setattr("core.storage_provider.get_storage_provider", _Storage)
    sched_store = ConnectorScheduleStore(db_path=tmp_path / "schedules.db")
    monkeypatch.setattr("core.connector_scheduler.get_schedule_store", lambda: sched_store)
    schedule = sched_store.create_schedule(
        name="NAS",
        connector_type="local_folder",
        config={"folder_path": str(nas), "inherit_permissions": False},
        target_library_id=library_id,
    )

    run_schedule_sync(schedule.id, store=store)

    assert _nomi(store, library_id) == {"b-buono.txt"}
    salvato = sched_store.get_schedule(schedule.id)
    assert salvato.last_status == "partial" and "a-rotto.docx" in salvato.last_error


def test_the_scheduled_sync_passes_the_antivirus_too(biblioteca, tmp_path, monkeypatch):
    """Lo faceva solo la sincronizzazione avviata a mano."""
    from core.antivirus import ScanResult

    nas = tmp_path / "nas"
    nas.mkdir()
    (nas / "infetto.txt").write_text("cattivo", encoding="utf-8")
    monkeypatch.setattr(
        "core.antivirus.scan_document",
        lambda content, filename="", actor="": ScanResult(is_clean=False, virus_name="Prova", details=""),
    )

    esito = _sincronizza(*biblioteca, _cartella(nas))

    assert _nomi(*biblioteca) == set() and "Prova" in esito.errors[0]


def test_an_unreadable_subfolder_of_a_registered_source_does_not_delete_its_documents(
    biblioteca, tmp_path, monkeypatch
):
    from core.folder_importer import scan_import_source

    monkeypatch.setattr("config.cfg", config.cfg.replace(FOLDER_SOURCES_INHERIT_PERMISSIONS=False))
    store, library_id = biblioteca
    nas = tmp_path / "nas"
    (nas / "riservata").mkdir(parents=True)
    (nas / "riservata" / "stipendi.txt").write_text("Stipendi", encoding="utf-8")
    fonte = store.add_import_source(library_id, str(nas))
    scan_import_source(store, library_id, fonte, str(tmp_path / "storage"))
    assert _nomi(store, library_id) == {"stipendi.txt"}
    vero = os.scandir

    def negato(percorso):
        if str(percorso).endswith("riservata"):
            raise PermissionError(13, "Accesso negato", str(percorso))
        return vero(percorso)

    monkeypatch.setattr(os, "scandir", negato)
    esito = scan_import_source(store, library_id, fonte, str(tmp_path / "storage"))

    assert _nomi(store, library_id) == {"stipendi.txt"} and "Accesso negato" in esito["failed"][0]["error"]
