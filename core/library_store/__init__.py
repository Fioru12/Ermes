"""Persistence layer for Ermes Knowledge libraries.

SQLite keeps the first local-first release easy to run. This package owns the
domain contract so a later PostgreSQL implementation can replace it without
changing the API surface.

`LibraryStore` is composed from one mixin per area (documents, ingestion,
search, notes, sources, privacy) on top of `StoreBase`, which owns database
access, access rules, libraries and members.
"""

from __future__ import annotations

from pathlib import Path

from core.library_store.common import (
    _QUERY_STOPWORDS,
    DocumentNameTakenError,
    LegalHoldError,
    LibraryAccessError,
    LibraryNotFoundError,
    resolve_storage_path,
    storage_relative_path,
)
from core.library_store.documents import DocumentsMixin
from core.library_store.ingestion import IngestionMixin
from core.library_store.notes import NotesMixin
from core.library_store.privacy import PrivacyMixin
from core.library_store.search import SearchMixin
from core.library_store.sources import SourcesMixin

__all__ = [
    "_QUERY_STOPWORDS",
    "DocumentNameTakenError",
    "LegalHoldError",
    "LibraryAccessError",
    "LibraryNotFoundError",
    "LibraryStore",
    "open_library_store",
    "resolve_storage_path",
    "storage_relative_path",
]


class LibraryStore(DocumentsMixin, IngestionMixin, SearchMixin, SourcesMixin, NotesMixin, PrivacyMixin):
    pass


def open_library_store(cfg) -> LibraryStore:
    """L'archivio scelto dalla configurazione: ERMES_DATABASE_URL, altrimenti SQLite.

    Fino al 24 dicembre 2026 l'applicazione, il worker e gli script passavano
    sempre il percorso SQLite, che ha la precedenza sull'URL: chi configurava
    PostgreSQL continuava a scrivere nel file locale senza saperlo. Chi ha
    davvero bisogno di un file preciso costruisce `LibraryStore(percorso)`.
    """
    if not cfg.DATABASE_URL:
        return LibraryStore(cfg.LIBRARY_DB_PATH)
    store = LibraryStore(database_url=cfg.DATABASE_URL)
    _refuse_to_hide_local_libraries(store, Path(cfg.LIBRARY_DB_PATH))
    return store


def _refuse_to_hide_local_libraries(store: LibraryStore, sqlite_path: Path) -> None:
    """Non parte su un PostgreSQL vuoto se i dati sono ancora nel file locale."""
    if not sqlite_path.is_file() or store.list_libraries():
        return
    import sqlite3
    from contextlib import closing

    try:
        with closing(sqlite3.connect(f"{sqlite_path.resolve().as_uri()}?mode=ro", uri=True)) as connection:
            count = connection.execute("SELECT COUNT(*) FROM libraries").fetchone()[0]
    except sqlite3.OperationalError:
        return  # file senza le tabelle di Ermes: niente da perdere
    if count:
        raise RuntimeError(
            f"ERMES_DATABASE_URL punta a un PostgreSQL vuoto, ma {sqlite_path} contiene {count} biblioteche. "
            "Copiale con `python scripts/migrate_sqlite_to_postgres.py`; per partire da zero sposta quel file altrove."
        )
