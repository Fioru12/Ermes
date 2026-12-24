"""Il database che si configura e' quello che si usa.

Fino al 24 dicembre 2026 l'applicazione passava sempre il percorso SQLite, che
ha la precedenza sull'URL: con ERMES_DATABASE_URL impostata biblioteche e
documenti restavano nel file locale. I test di parita' costruivano lo store a
mano con l'URL e passavano. Qui si parte dalla configurazione, come fa l'app.
"""

import io
import os
import tarfile
from concurrent.futures import ThreadPoolExecutor

import pytest

import api.libraries.common as common
import config
import core.library_store as library_store
from core import postgres_snapshot
from core.library_store import LibraryStore, open_library_store
from core.postgres_backend import DEFAULT_PG_DSN, connect
from tests.test_postgres_parity import _pg_available

DSN = os.environ.get("ERMES_TEST_DATABASE_URL", DEFAULT_PG_DSN)


class _Recorder:
    def __init__(self, database_path=None, database_url=None):
        self.path, self.url = database_path, database_url

    def list_libraries(self):
        return []


def test_the_app_opens_the_configured_url(monkeypatch, tmp_path):
    monkeypatch.setattr(library_store, "LibraryStore", _Recorder)
    monkeypatch.setattr(common, "_store", None)
    monkeypatch.setattr(common, "cfg", config.cfg.replace(BASE_DIR=str(tmp_path), DATABASE_URL="postgresql://db/ermes"))

    store = common.get_library_store()

    assert store.url == "postgresql://db/ermes" and store.path is None
    assert common.get_library_store() is store, "una connessione sola, non una per richiesta"


def test_no_product_code_opens_the_local_file_directly():
    """Chi costruisce LibraryStore(cfg.LIBRARY_DB_PATH) ignora la configurazione."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    offenders = [
        str(path.relative_to(root))
        for folder in ("api", "core", "scripts")
        for path in (root / folder).rglob("*.py")
        if "LibraryStore(cfg.LIBRARY_DB_PATH)" in path.read_text(encoding="utf-8")
        and path != root / "core" / "library_store" / "__init__.py"
    ]
    assert not offenders


def test_an_empty_postgres_does_not_hide_the_local_libraries(monkeypatch, tmp_path):
    cfg = config.cfg.replace(BASE_DIR=str(tmp_path), DATABASE_URL="postgresql://db/ermes")
    LibraryStore(cfg.LIBRARY_DB_PATH).create_library("Contratti")
    monkeypatch.setattr(library_store, "LibraryStore", _Recorder)

    with pytest.raises(RuntimeError, match="migrate_sqlite_to_postgres"):
        open_library_store(cfg)


@pytest.fixture
def pg(tmp_path):
    if not _pg_available():
        pytest.skip("PostgreSQL non raggiungibile su localhost:5433")
    store = open_library_store(config.cfg.replace(BASE_DIR=str(tmp_path), DATABASE_URL=DSN))
    assert store._is_postgres
    created = []
    original = store.create_library

    def create(*args, **kwargs):
        library = original(*args, **kwargs)
        created.append(library["id"])
        return library

    store.create_library = create
    yield store
    for library_id in created:
        store._exec_write("DELETE FROM libraries WHERE id = ?", (library_id,))
    store._backend.close()


@pytest.mark.postgres
def test_a_failed_query_does_not_block_the_next_ones(pg):
    with pytest.raises(Exception, match="non_esiste"):
        pg._exec("SELECT * FROM non_esiste")
    assert pg._exec_one("SELECT 1 AS uno") == {"uno": 1}


@pytest.mark.postgres
def test_a_read_does_not_leave_the_tables_locked(pg):
    pg._exec("SELECT * FROM libraries")
    other = connect(DSN)
    try:
        other.execute("SET LOCAL lock_timeout = '2s'")
        other.execute("LOCK TABLE libraries IN ACCESS EXCLUSIVE MODE")
    finally:
        other.rollback()
        other.close()


@pytest.mark.postgres
def test_it_reconnects_after_the_database_restarts(pg):
    pid = pg._exec_one("SELECT pg_backend_pid() AS pid")["pid"]
    other = connect(DSN)
    other.execute("SELECT pg_terminate_backend(%s)", (pid,))
    other.commit()
    other.close()
    pg._backend._last_used -= 60  # come dopo una pausa

    assert pg.list_libraries() is not None
    assert pg._exec_one("SELECT pg_backend_pid() AS pid")["pid"] != pid


@pytest.mark.postgres
def test_the_index_report_works(pg, tmp_path):
    library = pg.create_library("Verifica")
    pg.add_document(library["id"], "a.txt", "text/plain", b"a", "x/a.txt", chunks=["testo"])
    report = pg.verify_index_consistency(tmp_path, "modello")
    assert any(item["filename"] == "a.txt" for item in report["missing_originals"])


@pytest.mark.postgres
def test_the_backup_brings_the_database_back(pg):
    library = pg.create_library("Contratti\ttab \\ «è»", owner_id="capo")
    document = pg.add_document(library["id"], "a.txt", "text/plain", b"a", "x/a.txt", chunks=["riga uno\nriga due"])
    pg.set_document_acl(library["id"], document["id"], ["capo"])
    pg.store_chunk_embeddings(library["id"], document["id"], [[0.1, 0.2, 0.3]], "modello")
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w") as tar:
        rows = postgres_snapshot.add_to_tar(tar, DSN)
    assert rows["document_chunks"] >= 1

    pg._exec_write("DELETE FROM libraries WHERE id = ?", (library["id"],))
    later = pg.create_library("Creata dopo")
    archive.seek(0)
    with tarfile.open(fileobj=archive) as tar:
        postgres_snapshot.restore_from_tar(tar, DSN)

    names = [item["name"] for item in pg.list_libraries()]
    assert library["name"] in names and later["name"] not in names
    assert pg.list_document_acl(library["id"], document["id"])
    chunk = pg._exec_one("SELECT text, embedding_json FROM document_chunks WHERE document_id = ?", (document["id"],))
    assert chunk == {"text": "riga uno\nriga due", "embedding_json": [0.1, 0.2, 0.3]}
    found, _ = pg.search_with_profile(library["id"], "riga due")
    assert found, "la ricerca full-text va ricostruita"


@pytest.mark.postgres
def test_a_broken_archive_changes_nothing(pg):
    library = pg.create_library("Resta")
    whole, broken = io.BytesIO(), io.BytesIO()
    with tarfile.open(fileobj=whole, mode="w") as tar:
        postgres_snapshot.add_to_tar(tar, DSN)
    whole.seek(0)
    with tarfile.open(fileobj=whole) as source, tarfile.open(fileobj=broken, mode="w") as target:
        for member in source.getmembers():
            if not member.name.endswith("/libraries.copy"):
                target.addfile(member, source.extractfile(member))
    broken.seek(0)

    with tarfile.open(fileobj=broken) as tar, pytest.raises(KeyError):
        postgres_snapshot.restore_from_tar(tar, DSN)

    assert "Resta" in [item["name"] for item in pg.list_libraries()], library["id"]


@pytest.mark.postgres
def test_many_instances_can_start_together_on_an_empty_database(tmp_path):
    if not _pg_available():
        pytest.skip("PostgreSQL non raggiungibile su localhost:5433")
    with connect(DSN) as admin:
        admin.execute("DROP SCHEMA IF EXISTS avvio_insieme CASCADE")
        admin.execute("CREATE SCHEMA avvio_insieme")
    cfg = config.cfg.replace(
        BASE_DIR=str(tmp_path), DATABASE_URL=f"{DSN}?options=-csearch_path%3Davvio_insieme%2Cpublic"
    )
    try:
        with ThreadPoolExecutor(6) as pool:
            stores = list(pool.map(lambda _: open_library_store(cfg), range(6)))
        assert len({store._pgvector_enabled for store in stores}) == 1, "tutte con pgvector, o nessuna"
        for store in stores:
            store._backend.close()
    finally:
        with connect(DSN) as admin:
            admin.execute("DROP SCHEMA avvio_insieme CASCADE")
