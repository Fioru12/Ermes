"""
core/connectors/webdav.py
Nextcloud / ownCloud / WebDAV Enterprise Connector for Ermes Knowledge.
Interacts with WebDAV servers using standard HTTP PROPFIND and GET requests.
"""

from __future__ import annotations

import logging
import mimetypes
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import unquote, urljoin

import httpx
from defusedxml import ElementTree

from core.connectors.base import ConnectorFetchError
from core.connectors.listing import (
    MEDIA_TYPES,
    SUPPORTED_EXTENSIONS,
    ListingConnector,
    RemoteFile,
    extension,
    get_with_retry,
)

_logger = logging.getLogger(__name__)


PROPFIND_XML_BODY = """<?xml version="1.0" encoding="utf-8" ?>
<d:propfind xmlns:d="DAV:">
  <d:prop>
    <d:displayname/>
    <d:getcontentlength/>
    <d:getlastmodified/>
    <d:getetag/>
    <d:resourcetype/>
  </d:prop>
</d:propfind>"""


_NS = {"d": "DAV:"}


def _text(node: Any, path: str) -> str:
    found = node.find(path, _NS)
    return found.text.strip() if found is not None and found.text else ""


class WebDAVConnector(ListingConnector):
    """Connettore per istanze Nextcloud, ownCloud o server WebDAV generici.

    Configurazione richiesta:
    - base_url: URL base WebDAV (es. https://nextcloud.domain.com/remote.php/dav/files/username/)
    - username: nome utente
    - password: password o App Token
    - folder_path: sottocartella opzionale (default: '/')
    - verify_ssl: verifica certificati TLS (default: True)
    - max_files: limite massimo di file (default: 0, nessun limite)
    - recursive: legge anche le sottocartelle (default: True)
    - extensions: estensioni consentite
    """

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        raw_url = config.get("base_url", "").strip()
        if raw_url and not raw_url.endswith("/"):
            raw_url += "/"
        self.base_url = raw_url
        self.username = config.get("username", "").strip()
        self.password = config.get("password", "").strip()
        folder = config.get("folder_path", "/").strip().lstrip("/")
        if folder and not folder.endswith("/"):
            folder += "/"
        self.folder_path = folder
        self.recursive = bool(config.get("recursive", True))
        self.verify_ssl = bool(config.get("verify_ssl", True))
        self.allowed_extensions = set(config.get("extensions", list(SUPPORTED_EXTENSIONS)))

    def _get_target_url(self) -> str:
        if self.folder_path:
            return str(urljoin(self.base_url, self.folder_path))
        return str(self.base_url)


    def _get_client(self) -> httpx.Client:
        auth = httpx.BasicAuth(self.username, self.password) if (self.username and self.password) else None
        return httpx.Client(
            auth=auth,
            verify=self.verify_ssl,
            timeout=25.0,
            headers={"User-Agent": "Ermes-Knowledge/1.0 WebDAVConnector"},
        )

    def test_connection(self) -> tuple[bool, str]:
        if not self.base_url:
            return False, "URL WebDAV (base_url) non specificato"

        target_url = self._get_target_url()
        try:
            with self._get_client() as client:
                resp = client.request(
                    "PROPFIND",
                    target_url,
                    content=PROPFIND_XML_BODY,
                    headers={"Depth": "0", "Content-Type": "application/xml; charset=utf-8"},
                )
                if resp.status_code in (200, 207):
                    return True, f"Server WebDAV raggiungibile con successo ({target_url})"
                if resp.status_code in (401, 403):
                    return False, f"Autenticazione WebDAV fallita (status {resp.status_code})"
                return False, f"Risposta WebDAV inattesa (status {resp.status_code}): {resp.text[:200]}"
        except Exception as exc:
            _logger.warning("Test connessione WebDAV fallito per %s: %s", target_url, exc)
            return False, f"Errore di rete verso WebDAV ({target_url}): {exc}"

    def source_key(self) -> str:
        return f"webdav:{self._get_target_url()}"

    def _new_client(self) -> httpx.Client:
        return self._get_client()

    def _list_files(self) -> list[RemoteFile]:
        ok, msg = self.test_connection()
        if not ok:
            raise ConnectorFetchError(msg)

        target = self._get_target_url()
        # Il server dice i percorsi: si seguono solo quelli dentro la cartella
        # scelta, mai un altro indirizzo a cui arriverebbero le credenziali.
        inside = unquote(target)
        files: dict[str, RemoteFile] = {}
        folders = [target]
        visited: set[str] = set()
        while folders:
            folder = folders.pop()
            if unquote(folder).rstrip("/") in visited:
                continue
            visited.add(unquote(folder).rstrip("/"))
            try:
                resp = self._http().request(
                    "PROPFIND",
                    folder,
                    content=PROPFIND_XML_BODY,
                    headers={"Depth": "1", "Content-Type": "application/xml; charset=utf-8"},
                )
                if resp.status_code not in (200, 207):
                    self._partial_listing(f"Cartella WebDAV non letta (HTTP {resp.status_code}): {unquote(folder)}")
                    continue
                nodes = ElementTree.fromstring(resp.content).findall("d:response", _NS)
            except Exception as exc:
                self._partial_listing(f"Cartella WebDAV non letta: {unquote(folder)}: {exc}")
                continue

            for node in nodes:
                href = _text(node, "d:href")
                url = urljoin(self.base_url, href)
                if not href or not unquote(url).startswith(inside):
                    continue
                if href.endswith("/") or node.find(".//d:resourcetype/d:collection", _NS) is not None:
                    if self.recursive:
                        folders.append(url if url.endswith("/") else f"{url}/")
                elif file := self._describe(node, href, url):
                    files[file.id] = file
        return list(files.values())

    def _describe(self, node: Any, href: str, url: str) -> RemoteFile | None:
        name = PurePosixPath(unquote(href)).name
        ext = extension(name)
        if ext not in self.allowed_extensions:
            return None
        size = _text(node, ".//d:getcontentlength")
        modified = _text(node, ".//d:getlastmodified")
        etag = _text(node, ".//d:getetag")
        return RemoteFile(
            id=unquote(url),
            name=name,
            media_type=MEDIA_TYPES.get(ext) or mimetypes.guess_type(name)[0] or "application/octet-stream",
            source_url=unquote(url),
            last_modified=modified,
            version=etag,
            size=int(size) if size.isdigit() else 0,
            metadata={"href": unquote(href), "size": int(size) if size.isdigit() else 0, "url": url},
        )

    def _download(self, file: RemoteFile) -> bytes:
        response = get_with_retry(self._http(), file.metadata["url"])
        response.raise_for_status()
        return response.content
