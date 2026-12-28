"""
core/connectors/local_folder.py
Local Shared Folder / NAS Network Drive Connector for Ermes Knowledge.
Scans local directories or mounted SMB/NFS network drives for supported documents.

Permessi: con ``inherit_permissions`` (attivo di default) ogni file porta con
se' chi lo puo' leggere sulla condivisione (permessi NTFS, vedi
core/connectors/ntfs_permissions.py). Se i permessi non si leggono — Ermes
non su Windows, pywin32 assente, accesso negato — il documento resta chiuso:
visibile solo al proprietario della biblioteca e agli amministratori. Vale
anche per le cartelle collegate prima di questa funzione (decisione del 28
novembre 2026). ``inherit_permissions: false`` lo spegne: i documenti seguono
le regole della biblioteca.
"""

from __future__ import annotations

import logging
import mimetypes
import os
import sys
from pathlib import Path
from typing import Any

from core.connectors.base import ConnectorFetchError
from core.connectors.listing import MEDIA_TYPES, SUPPORTED_EXTENSIONS, ListingConnector, RemoteFile
from core.connectors.ntfs_permissions import ntfs_acl_to_principals, read_ntfs_acl

_logger = logging.getLogger(__name__)


def ntfs_permissions_readable() -> bool:
    """Vero se su questa macchina si possono leggere i permessi NTFS."""
    if sys.platform != "win32":
        return False
    try:
        import win32security  # type: ignore[import-not-found]  # noqa: F401
    except ImportError:
        return False
    return True


class LocalFolderConnector(ListingConnector):
    """
    Connettore per scansione ed estrazione da cartelle locali o mount NAS (SMB/NFS).
    """

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.folder_path = Path(config.get("folder_path", "")).expanduser().resolve()
        self.recursive = bool(config.get("recursive", True))
        self.allowed_extensions = set(config.get("extensions", list(SUPPORTED_EXTENSIONS)))
        self.inherit_permissions = bool(config.get("inherit_permissions", True))

    def source_key(self) -> str:
        return f"local_folder:{self.folder_path}"

    def test_connection(self) -> tuple[bool, str]:
        if not str(self.folder_path):
            return False, "Percorso cartella non specificato"

        if not self.folder_path.exists():
            return False, f"Il percorso non esiste: {self.folder_path}"

        if not self.folder_path.is_dir():
            return False, f"Il percorso non è una directory: {self.folder_path}"

        if not os.access(self.folder_path, os.R_OK):
            return False, f"Permesso di lettura negato per: {self.folder_path}"

        if self.inherit_permissions and not ntfs_permissions_readable():
            return True, (
                f"Cartella raggiungibile e leggibile ({self.folder_path}), ma i permessi NTFS non si possono leggere"
                " su questa installazione: i documenti resteranno chiusi (visibili solo al proprietario della"
                " biblioteca e agli amministratori). Ermes deve girare su Windows per ereditarli."
            )
        return True, f"Cartella raggiungibile e leggibile ({self.folder_path})"

    def _list_files(self) -> list[RemoteFile]:
        ok, msg = self.test_connection()
        if not ok:
            raise ConnectorFetchError(msg)

        files: list[RemoteFile] = []

        def illeggibile(error: OSError) -> None:
            # Una sottocartella illeggibile o la condivisione che si stacca a
            # meta' scansione. os.walk lo segnala; rglob la saltava in silenzio,
            # e i suoi documenti risultavano cancellati.
            self._partial_listing(f"Cartella non letta: {error}")

        for folder, subfolders, names in os.walk(self.folder_path, onerror=illeggibile):
            if not self.recursive:
                subfolders.clear()
            for name in names:
                file_path = Path(folder) / name
                ext = file_path.suffix.lower()
                if ext not in self.allowed_extensions:
                    continue
                try:
                    files.append(self._describe(file_path, ext))
                except OSError as error:
                    self._partial_listing(f"{name}: {error}")
        return files

    def _describe(self, file_path: Path, ext: str) -> RemoteFile:
        stat = file_path.stat()
        rel_path = str(file_path.relative_to(self.folder_path))
        return RemoteFile(
            id=f"local_folder:{rel_path}",
            name=file_path.name,
            media_type=MEDIA_TYPES.get(ext) or mimetypes.guess_type(file_path.name)[0] or "application/octet-stream",
            source_url=f"file://{file_path}",
            last_modified=str(int(stat.st_mtime)),
            version=f"{stat.st_mtime_ns}:{stat.st_size}",
            size=stat.st_size,
            metadata={
                "relative_path": rel_path,
                "absolute_path": str(file_path),
                "file_size": stat.st_size,
                "extension": ext,
            },
        )

    def _download(self, file: RemoteFile) -> bytes:
        return Path(file.metadata["absolute_path"]).read_bytes()

    def _principals(self, file: RemoteFile) -> tuple[str, ...] | None:
        if not self.inherit_permissions:
            return None
        return ntfs_acl_to_principals(read_ntfs_acl(Path(file.metadata["absolute_path"])))
