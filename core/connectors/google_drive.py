"""core/connectors/google_drive.py
Google Drive Enterprise Cloud Connector with incremental Delta Sync.
Interacts with Google Drive API v3.
"""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import quote, urlencode

import httpx

from core.connectors.base import ConnectorFetchError, DeltaSyncResult, ListingReport
from core.connectors.listing import (
    MEDIA_TYPES,
    SUPPORTED_EXTENSIONS,
    CloudListingConnector,
    RemoteFile,
    extension,
    get_with_retry,
    is_transient,
)

_logger = logging.getLogger(__name__)


def drive_permissions_to_principals(permissions: list[dict]) -> tuple[str, ...] | None:
    """Traduce i permessi Drive di un file. "Chiunque" o "tutto il dominio": None."""
    principals: set[str] = set()
    for permission in permissions:
        if permission.get("type") in {"anyone", "domain"}:
            return None
        if permission.get("emailAddress"):
            principals.add(str(permission["emailAddress"]))
    return tuple(sorted(principals))

_FOLDER = "application/vnd.google-apps.folder"
_NATIVE = "application/vnd.google-apps."
# I documenti creati in Google non sono file: si scaricano solo esportandoli.
_EXPORT = {
    _NATIVE + "document": ".docx",
    _NATIVE + "spreadsheet": ".xlsx",
    _NATIVE + "presentation": ".pptx",
}
_EXTENSION_BY_MIME = {mime: ext for ext, mime in reversed(MEDIA_TYPES.items())}
_FILE_FIELDS = "id,name,mimeType,modifiedTime,md5Checksum,size,trashed,webViewLink"


class GoogleDriveConnector(CloudListingConnector):
    """Connettore enterprise per Google Drive con supporto a token incrementale.

    `folder_id` limita l'importazione a una cartella e alle sue sottocartelle;
    "root" (predefinito) vuol dire tutti i file visibili all'account.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.access_token = config.get("access_token", "").strip()
        self.folder_id = config.get("folder_id", "root").strip() or "root"
        if not re.fullmatch(r"[\w-]+", self.folder_id):
            raise ValueError("ID della cartella Google Drive non valido")
        self.inherit_permissions = bool(config.get("inherit_permissions", True))

    def source_key(self) -> str:
        return f"google_drive:{self.folder_id}"

    def legacy_source_key(self) -> str | None:
        return self.__class__.__name__

    def _get(self, url: str) -> httpx.Response:
        return get_with_retry(self._http(), url, headers=self._get_headers())

    def _principals(self, file: RemoteFile) -> tuple[str, ...] | None:
        """Chi vede il file su Drive. Illeggibile = nessuno (chiude)."""
        if not self.inherit_permissions:
            return None
        url = (
            f"https://www.googleapis.com/drive/v3/files/{file.id}/permissions"
            "?fields=permissions(type,emailAddress,role,domain)&supportsAllDrives=true"
        )
        try:
            res = self._get(url)
        except Exception as error:
            _logger.warning("Permessi del file %s non leggibili: %s", file.id, error)
            self._uncertain_permissions = True
            return ()
        if res.status_code != 200:
            _logger.warning("Permessi del file %s non leggibili (HTTP %s)", file.id, res.status_code)
            self._uncertain_permissions = self._uncertain_permissions or is_transient(res)
            return ()
        return drive_permissions_to_principals(res.json().get("permissions", []))

    def _get_headers(self) -> dict[str, str]:
        if not self.access_token:
            raise ValueError("Token di accesso Google Drive mancante (access_token)")
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
        }

    def test_connection(self) -> tuple[bool, str]:
        try:
            res = self._get("https://www.googleapis.com/drive/v3/about?fields=user")
            if res.status_code == 200:
                user_data = res.json().get("user", {})
                email = user_data.get("emailAddress", "utente sconosciuto")
                return True, f"Connessione Google Drive riuscita (Account: {email})"
            return False, f"Errore Google Drive API ({res.status_code}): {res.text[:200]}"
        except Exception as e:
            return False, f"Errore connessione Google Drive: {e}"
        finally:
            self._close()

    @staticmethod
    def _to_file(info: dict[str, Any]) -> RemoteFile | None:
        file_id = str(info.get("id", ""))
        name = str(info.get("name", file_id))
        mime = str(info.get("mimeType", ""))
        if mime.startswith(_NATIVE):
            if mime not in _EXPORT:
                return None  # moduli, disegni, collegamenti: niente testo da esportare
            name += _EXPORT[mime]
        elif extension(name) not in SUPPORTED_EXTENSIONS:
            # Su Drive un PDF puo' chiamarsi solo "Contratto".
            if mime not in _EXTENSION_BY_MIME:
                return None
            name += _EXTENSION_BY_MIME[mime]
        modified = str(info.get("modifiedTime", ""))
        return RemoteFile(
            id=file_id,
            name=name,
            media_type=MEDIA_TYPES[extension(name)],
            source_url=str(info.get("webViewLink", "")),
            last_modified=modified,
            version=f"{modified}|{info.get('md5Checksum', '')}|{name}" if modified else "",
            size=int(info.get("size") or 0),
            metadata={"size": info.get("size", 0), "export": mime in _EXPORT},
        )

    def _list_files(self) -> list[RemoteFile]:
        files: dict[str, RemoteFile] = {}
        whole_drive = self.folder_id == "root"
        folders = [self.folder_id]
        visited: set[str] = set()
        first = True
        while folders:
            folder = folders.pop()
            if folder in visited:
                continue
            visited.add(folder)
            params = {
                "q": "trashed = false" if whole_drive else f"'{folder}' in parents and trashed = false",
                "fields": f"nextPageToken,files({_FILE_FIELDS})",
                "pageSize": "100",
            }
            if not whole_drive:
                # La cartella puo' stare in un Drive condiviso.
                params |= {"supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}
            while True:
                res = self._get(f"https://www.googleapis.com/drive/v3/files?{urlencode(params)}")
                if res.status_code != 200:
                    message = f"Elenco Google Drive non riuscito (HTTP {res.status_code}): {res.text[:200]}"
                    if first:
                        raise ConnectorFetchError(message)
                    self._partial_listing(message)
                    break
                first = False
                body = res.json()
                for info in body.get("files", []):
                    if info.get("mimeType") == _FOLDER:
                        if not whole_drive:
                            folders.append(str(info.get("id", "")))
                    elif file := self._to_file(info):
                        files[file.id] = file
                if not body.get("nextPageToken"):
                    break
                params["pageToken"] = body["nextPageToken"]
        return list(files.values())

    def _download(self, file: RemoteFile) -> bytes:
        url = f"https://www.googleapis.com/drive/v3/files/{file.id}"
        if file.metadata.get("export"):
            return self._content(self._get(f"{url}/export?mimeType={quote(file.media_type, safe='')}"))
        return self._content(self._get(f"{url}?alt=media&supportsAllDrives=true"))

    def fetch_delta(self, delta_token: str | None = None) -> DeltaSyncResult:
        """Sincronizzazione incrementale basata sulla Changes API di Google Drive.

        Con una cartella scelta fa una scansione completa: le modifiche
        arrivano per tutto il Drive, e porterebbero dentro il resto.
        """
        if self.folder_id != "root":
            documents = self.fetch_documents()
            return DeltaSyncResult(connector_type="google_drive", updated_documents=documents, errors=list(self.errors))
        self.errors = []
        self.listing = None
        try:
            return self._fetch_delta(delta_token)
        finally:
            self._close()

    def _fetch_delta(self, delta_token: str | None) -> DeltaSyncResult:
        if not delta_token:
            # Il segnalibro si prende prima della scansione: cio' che cambia
            # nel frattempo ricompare la volta dopo.
            start = self._get("https://www.googleapis.com/drive/v3/changes/startPageToken")
            if start.status_code != 200:
                raise ConnectorFetchError(f"Google Drive non leggibile (HTTP {start.status_code}): {start.text[:200]}")
            files = self._list_files_for_delta()
            documents, errors, done = self._read_changes(files)
            complete = bool(self.listing and self.listing.complete)
            return DeltaSyncResult(
                connector_type="google_drive",
                updated_documents=documents,
                next_delta_token=start.json().get("startPageToken") if done and complete else None,
                errors=[*self.errors, *errors],
            )

        # Lo stesso file puo' cambiare piu' volte: vale l'ultima.
        changes: dict[str, dict[str, Any]] = {}
        page_token: str | None = delta_token
        new_start_token: str | None = None
        while page_token:
            res = self._get(
                f"https://www.googleapis.com/drive/v3/changes?pageToken={page_token}"
                "&includeRemoved=true"
                f"&fields=nextPageToken,newStartPageToken,changes(fileId,removed,file({_FILE_FIELDS}))"
            )
            if res.status_code != 200:
                return DeltaSyncResult(
                    connector_type="google_drive",
                    updated_documents=[],
                    next_delta_token=delta_token,
                    errors=[f"Errore Google Drive Changes API ({res.status_code}): {res.text[:200]}"],
                )
            body = res.json()
            for change in body.get("changes", []):
                changes[str(change.get("fileId", ""))] = change
            new_start_token = body.get("newStartPageToken")
            page_token = body.get("nextPageToken")

        deleted = [i for i, c in changes.items() if c.get("removed") or (c.get("file") or {}).get("trashed")]
        gone = set(deleted)
        changed = [f for i, c in changes.items() if i not in gone and (f := self._to_file(c.get("file") or {}))]
        documents, errors, done = self._read_changes(changed)
        return DeltaSyncResult(
            connector_type="google_drive",
            updated_documents=documents,
            deleted_document_ids=deleted,
            next_delta_token=(new_start_token or delta_token) if done else delta_token,
            errors=errors,
        )

    def _list_files_for_delta(self) -> list[RemoteFile]:
        self._complete = True
        files = self._list_files()
        self.listing = ListingReport(seen_ids=frozenset(f.id for f in files), complete=self._complete)
        return files
