"""Connettori che prima elencano l'origine e poi scaricano un file alla volta.

Fino al 28 dicembre 2026 ogni connettore scaricava tutto in memoria e poi
importava: un archivio grande non ci stava, un'interruzione faceva ripartire da
zero, e ogni sincronizzazione riscaricava anche i file mai cambiati. Qui:

- l'elenco si legge per intero prima di scaricare, cosi' si sa subito quali
  file sono spariti dall'origine;
- un file con la stessa versione gia' importata non si riscarica, ma i suoi
  permessi si rileggono sempre: un accesso tolto all'origine deve sparire anche
  se il file non cambia. E' anche cio' che fa riprendere una sincronizzazione
  interrotta da dov'era;
- ogni file non letto finisce in `errors`, che chi sincronizza vede.
"""

from __future__ import annotations

import logging
import random
import time
from abc import abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

import httpx

from config import cfg
from core.connectors.base import BaseConnector, ConnectorFetchError, ListingReport, RemoteDocument

_logger = logging.getLogger(__name__)

MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".csv": "text/csv",
    ".rtf": "application/rtf",
    ".eml": "message/rfc822",
    ".msg": "application/vnd.ms-outlook",
}

SUPPORTED_EXTENSIONS = set(MEDIA_TYPES)

_MOMENTANEI = {429, 500, 502, 503, 504}
_TENTATIVI = 5
_ATTESA_MASSIMA = 60.0


def extension(name: str) -> str:
    return PurePosixPath(name).suffix.lower()


def _is_rate_limited(response: httpx.Response) -> bool:
    """Google segnala "troppe richieste" anche con 403, distinguibile solo dal motivo."""
    return response.status_code == 429 or (
        response.status_code == 403 and "ratelimitexceeded" in response.text[:2000].lower()
    )


def is_transient(response: httpx.Response) -> bool:
    """Vero se la stessa richiesta puo' riuscire piu' tardi (401: accesso da rinnovare)."""
    return response.status_code in _MOMENTANEI or response.status_code == 401 or _is_rate_limited(response)


def get_with_retry(client: httpx.Client, url: str, headers: dict[str, str] | None = None, **kwargs: Any) -> httpx.Response:
    """GET che rispetta "troppe richieste": attende quanto chiede il servizio, poi riprova."""
    for tentativo in range(_TENTATIVI):
        ultimo = tentativo == _TENTATIVI - 1
        attesa = min(2.0**tentativo + random.random(), _ATTESA_MASSIMA)  # nosec B311: solo per sfalsare i tentativi
        try:
            response = client.get(url, headers=headers, **kwargs)
        except httpx.TransportError:
            if ultimo:
                raise
        else:
            if ultimo or not (response.status_code in _MOMENTANEI or _is_rate_limited(response)):
                return response
            richiesta = response.headers.get("retry-after", "")
            if richiesta.isdigit():
                attesa = min(float(richiesta), _ATTESA_MASSIMA)
        time.sleep(attesa)
    raise AssertionError("irraggiungibile")


class DownloadError(RuntimeError):
    """Un file non scaricato. `transient`: vale la pena riprovare alla prossima sincronizzazione."""

    def __init__(self, message: str, transient: bool) -> None:
        super().__init__(message)
        self.transient = transient


@dataclass(frozen=True)
class RemoteFile:
    """Una riga dell'elenco dell'origine, prima di scaricarne il contenuto."""

    id: str
    name: str
    media_type: str
    source_url: str
    last_modified: str
    # Cambia quando cambia il file. Vuota: non si sa, si scarica sempre.
    version: str = ""
    size: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


class ListingConnector(BaseConnector):
    """Base dei connettori a elenco. Le sottoclassi dicono come si elenca e come si scarica."""

    # Sopra questa misura il file non si scarica. None: nessun limite.
    max_file_bytes: int | None = None

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        # 0: nessun limite. Era 200, e i file oltre i primi 200 non arrivavano
        # mai, senza che nessuno lo dicesse.
        self.max_files = max(0, int(config.get("max_files") or 0))
        self._complete = True
        self._client: Any = None  # httpx per le origini web, boto3 per S3

    @abstractmethod
    def _list_files(self) -> list[RemoteFile]:
        """Tutti i file importabili. Solleva ConnectorFetchError se non si legge niente."""

    @abstractmethod
    def _download(self, file: RemoteFile) -> bytes:
        """Il contenuto del file, o un'eccezione."""

    def _principals(self, file: RemoteFile) -> tuple[str, ...] | None:
        return None

    def _new_client(self) -> httpx.Client:
        return httpx.Client(timeout=30.0)

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = self._new_client()
        client: httpx.Client = self._client
        return client

    def _close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def _partial_listing(self, message: str) -> None:
        """L'elenco e' incompleto: lo si dice, e non si toglie niente da Ermes."""
        _logger.warning("%s: %s", self.source_key(), message)
        self.errors.append(message)
        self._complete = False

    def iter_documents(self, known_versions: dict[str, str] | None = None) -> Iterator[RemoteDocument]:
        # Non e' un generatore: l'elenco va letto subito, perche' chi
        # sincronizza toglie i file spariti prima di importare quelli nuovi.
        self.errors = []
        self.listing = None
        self._complete = True
        try:
            files = self._list_files()
        except Exception:
            self._close()
            raise
        if self.max_files and len(files) > self.max_files:
            self._partial_listing(f"Limite di {self.max_files} file raggiunto: altri {len(files) - self.max_files} non importati")
            files = files[: self.max_files]
        self.listing = ListingReport(seen_ids=frozenset(f.id for f in files), complete=self._complete)
        return self._stream(files, known_versions or {})

    def fetch_documents(self) -> list[RemoteDocument]:
        return list(self.iter_documents())

    def _stream(self, files: list[RemoteFile], known: dict[str, str]) -> Iterator[RemoteDocument]:
        try:
            for file in files:
                try:
                    yield self._read(file, unchanged=bool(file.version) and known.get(file.id) == file.version)
                except Exception as error:
                    _logger.warning("%s: %s non letto: %s", self.source_key(), file.name, error)
                    self.errors.append(f"{file.name}: {error}")
                    yield self._permissions_only(file)
        finally:
            self._close()

    def _read(self, file: RemoteFile, unchanged: bool = False) -> RemoteDocument:
        if unchanged:
            return self._document(file, None)
        if self.max_file_bytes and file.size > self.max_file_bytes:
            raise DownloadError(f"file troppo grande ({file.size // 1_048_576} MB)", transient=False)
        return self._document(file, self._download(file))

    def _permissions_only(self, file: RemoteFile) -> RemoteDocument:
        """Contenuto non letto: se il file era gia' in Ermes i permessi si aggiornano lo stesso.

        Altrimenti un accesso tolto all'origine resterebbe valido qui finche'
        il download non riesce.
        """
        return self._document(file, None)

    def _document(self, file: RemoteFile, content: bytes | None) -> RemoteDocument:
        return RemoteDocument(
            id=file.id,
            name=file.name,
            content=content or b"",
            media_type=file.media_type,
            source_url=file.source_url,
            last_modified=file.last_modified,
            metadata=file.metadata,
            allowed_principals=self._principals(file),
            version=file.version,
            unchanged=content is None,
        )


class CloudListingConnector(ListingConnector):
    """Origini HTTP: stesso limite di dimensione dei caricamenti a mano."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.max_file_bytes = cfg.ADMIN_MAX_UPLOAD_MB * 1024 * 1024
        # Un permesso non letto per un guasto momentaneo: il file resta chiuso
        # e la sincronizzazione incrementale non deve considerarlo a posto.
        self._uncertain_permissions = False

    @staticmethod
    def _content(response: httpx.Response) -> bytes:
        if response.status_code != 200:
            raise DownloadError(f"download non riuscito (HTTP {response.status_code})", is_transient(response))
        return response.content

    def _read_changes(self, files: list[RemoteFile]) -> tuple[list[RemoteDocument], list[str], bool]:
        """Scarica i file cambiati. Il terzo valore e' falso se qualcosa va ripreso.

        Chi sincronizza con un segnalibro lo fa avanzare solo se e' vero: un
        segnalibro avanzato oltre un file non scaricato lo perde per sempre.
        """
        documents: list[RemoteDocument] = []
        errors: list[str] = []
        done = True
        self._uncertain_permissions = False
        for file in files:
            try:
                documents.append(self._read(file))
            except (DownloadError, httpx.HTTPError) as error:
                errors.append(f"{file.name}: {error}")
                documents.append(self._permissions_only(file))
                done = done and isinstance(error, DownloadError) and not error.transient
        return documents, errors, done and not self._uncertain_permissions


__all__ = [
    "MEDIA_TYPES",
    "SUPPORTED_EXTENSIONS",
    "CloudListingConnector",
    "ConnectorFetchError",
    "DownloadError",
    "ListingConnector",
    "RemoteFile",
    "extension",
    "get_with_retry",
    "is_transient",
]
