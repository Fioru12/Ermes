"""Shared pieces of the library endpoints: the store singleton and permission/storage helpers."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from fastapi import HTTPException

from config import cfg
from core.library_store import (
    LibraryAccessError,
    LibraryNotFoundError,
    LibraryStore,
    open_library_store,
    resolve_storage_path,
)
from core.storage_provider import get_storage_provider

_logger = logging.getLogger(__name__)

_store_lock = threading.Lock()
_store: LibraryStore | None = None
_store_target: str = ""


def get_library_store() -> LibraryStore:
    """Singleton legato all'archivio configurato (PostgreSQL o file SQLite).

    Se cfg cambia (test con BASE_DIR temporanei, o un deployment che ripunta
    altrove), l'istanza vecchia punta a un file magari piu' esistente: la si
    ricrea invece di restituire un store morto.
    """
    global _store, _store_target
    target = cfg.DATABASE_URL or str(Path(cfg.LIBRARY_DB_PATH))
    if _store is None or _store_target != target:
        with _store_lock:
            if _store is None or _store_target != target:
                _store = open_library_store(cfg)
                _store_target = target
    return _store


def _require_library_member_manager(store: LibraryStore, library_id: str, actor: dict) -> None:
    try:
        if not store.can_manage_library_members(library_id, actor):
            raise HTTPException(
                status_code=403, detail="Solo il proprietario, un manager o un amministratore possono gestire i collaboratori"
            )
    except (LibraryNotFoundError, LibraryAccessError) as error:
        raise HTTPException(status_code=404, detail="Biblioteca non trovata") from error


def _unlink_storage_paths(paths: list[str], root: str | Path | None = None) -> None:
    """Unlink storage files returned by the store, never outside the root.

    The storage root is owned by the API layer (same boundary as reindex);
    path safety mirrors resolve_storage_path + relative_to there. `root`
    defaults to the configured storage dir; tests may pass a narrower root.
    """
    if str(getattr(cfg, "STORAGE_BACKEND", "local")).lower() == "s3":
        # Prima qui si cancellavano solo file locali: con S3 l'originale di un
        # documento eliminato restava nel bucket.
        storage = get_storage_provider()
        for rel in paths:
            if not storage.delete(rel):
                _logger.error("Originale %s non cancellato dallo storage S3: va tolto a mano", rel)
    root = Path(root or cfg.LIBRARY_STORAGE_DIR).resolve()
    for rel in paths:
        try:
            target = resolve_storage_path(rel, cfg.LIBRARY_STORAGE_DIR)
            target.resolve().relative_to(root)
        except (ValueError, OSError):
            continue
        try:
            target.unlink(missing_ok=True)
        except OSError:
            continue
        parent = target.parent
        for _ in range(3):
            if parent == root or root not in parent.parents:
                break
            try:
                parent.rmdir()
            except OSError:
                break
            parent = parent.parent
