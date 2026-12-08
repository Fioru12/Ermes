"""Copiare e ripristinare database SQLite mentre sono in uso.

In modalita' WAL le scritture recenti stanno nel file `-wal`: copiare solo il
file principale produce un archivio senza di esse, e sostituirlo lasciando il
vecchio `-wal` mescola due database. Qui si usa la funzione di backup di
SQLite, che legge e scrive attraverso il database stesso. Usato da
core/backup_manager.py e da scripts/backup.py. Solo libreria standard.
"""

from __future__ import annotations

import os
import sqlite3
import tarfile
import tempfile
import time
from contextlib import closing
from pathlib import Path

_HEADER = b"SQLite format 3\x00"
_SIDECARS = ("-wal", "-shm", "-journal")
_RESTORE_TIMEOUT_SECONDS = 60.0


def is_sqlite(path: str | Path) -> bool:
    try:
        with open(path, "rb") as handle:
            return handle.read(len(_HEADER)) == _HEADER
    except OSError:
        return False


def sidecar_of(name: str) -> str | None:
    """Il database a cui appartiene un file `-wal`/`-shm`/`-journal`, o None."""
    for suffix in _SIDECARS:
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return None


def snapshot(source: str | Path, destination: str | Path) -> None:
    """Una copia coerente del database, scritture non ancora riversate comprese."""
    with closing(sqlite3.connect(str(source), timeout=30)) as src, closing(sqlite3.connect(str(destination))) as dst:
        src.backup(dst)


def add_to_tar(tar: tarfile.TarFile, source: str | Path, arcname: str) -> None:
    """Come `tar.add`, ma ogni database SQLite entra come copia coerente."""
    source = Path(source)
    if source.is_dir() and not source.is_symlink():
        tar.add(source, arcname=arcname, recursive=False)
        for child in sorted(source.iterdir()):
            add_to_tar(tar, child, f"{arcname}/{child.name}")
        return
    owner = sidecar_of(source.name)
    if owner and is_sqlite(source.with_name(owner)):
        return  # gia' dentro la copia del database
    if not is_sqlite(source):
        tar.add(source, arcname=arcname)
        return
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / source.name
        snapshot(source, copy)
        tar.add(copy, arcname=arcname)


def put_in_place(source: str | Path, target: str | Path) -> None:
    """Mette `source` (un file appena estratto, che puo' essere spostato) in `target`."""
    source, target = Path(source), Path(target)
    if not is_sqlite(source):
        os.replace(source, target)
        return
    if is_sqlite(target):
        deadline = time.monotonic() + _RESTORE_TIMEOUT_SECONDS

        def give_up_if_locked(status: int, remaining: int, total: int) -> None:
            if time.monotonic() > deadline:
                raise TimeoutError(f"Database occupato, ripristino non riuscito: fermare Ermes ({target.name})")

        try:
            with closing(sqlite3.connect(str(source))) as src, closing(sqlite3.connect(str(target))) as dst:
                src.backup(dst, pages=1000, progress=give_up_if_locked)
            source.unlink()
            return
        except sqlite3.DatabaseError as error:
            if isinstance(error, sqlite3.OperationalError):
                raise
            # Destinazione danneggiata: si sostituisce il file intero, sotto.
    for suffix in _SIDECARS:
        target.with_name(target.name + suffix).unlink(missing_ok=True)
    os.replace(source, target)
