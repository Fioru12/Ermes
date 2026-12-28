"""
core/connectors/microsoft_graph.py
Microsoft 365 SharePoint and OneDrive Enterprise Connector.
Interacts with Microsoft Graph API using OAuth2 Client Credentials flow.
"""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import quote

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


def graph_permissions_to_principals(permissions: list[dict]) -> tuple[str, ...] | None:
    """Traduce i permessi Graph di un file in un elenco di identita'.

    Un link aperto a chiunque o a tutta l'organizzazione vuol dire che chi e'
    nella biblioteca lo vedrebbe comunque: None, nessun vincolo aggiuntivo.
    """
    principals: set[str] = set()
    for permission in permissions:
        if (permission.get("link") or {}).get("scope") in {"anonymous", "organization"}:
            return None
        granted = [permission.get("grantedToV2"), permission.get("grantedTo")]
        granted += list(permission.get("grantedToIdentitiesV2") or []) + list(
            permission.get("grantedToIdentities") or []
        )
        for identity in granted:
            for kind in ("user", "siteUser", "group", "siteGroup"):
                entity = (identity or {}).get(kind) or {}
                name = entity.get("email") or entity.get("userPrincipalName") or entity.get("loginName")
                if name:
                    principals.add(str(name))
    return tuple(sorted(principals))


class MicrosoftGraphConnector(CloudListingConnector):
    """
    Connettore per Microsoft SharePoint & OneDrive tramite Microsoft Graph API.
    Configurazione richiesta:
    - tenant_id: Azure Tenant ID
    - client_id: Azure Application (Client) ID
    - client_secret: Azure Application Secret
    - drive_id: ID della raccolta documenti (drive) di SharePoint/OneDrive
    - folder_path: cartella da importare, con le sue sottocartelle (vuota o '/': tutto)
    """

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.tenant_id = config.get("tenant_id", "")
        self.client_id = config.get("client_id", "")
        self.client_secret = config.get("client_secret", "")
        self.drive_id = config.get("drive_id", "")
        self.folder_path = str(config.get("folder_path") or "").strip().strip("/")
        # Spento solo su richiesta esplicita: senza, un file riservato su
        # SharePoint diventa visibile a tutta la biblioteca.
        self.inherit_permissions = bool(config.get("inherit_permissions", True))
        self._headers: dict[str, str] = {}

    def source_key(self) -> str:
        return f"microsoft_graph:{self.drive_id}:{self.folder_path}"

    def legacy_source_key(self) -> str | None:
        return self.__class__.__name__

    def _drive_base(self) -> str:
        return (
            f"https://graph.microsoft.com/v1.0/drives/{self.drive_id}"
            if self.drive_id
            else "https://graph.microsoft.com/v1.0/me/drive"
        )

    def _get(self, url: str, **kwargs: Any) -> httpx.Response:
        """GET autenticata. L'accesso dura circa un'ora: se scade a meta', si rinnova."""
        if not self._headers:
            self._headers = {"Authorization": f"Bearer {self._get_access_token()}"}
        response = get_with_retry(self._http(), url, headers=self._headers, **kwargs)
        if response.status_code == 401:
            self._headers = {"Authorization": f"Bearer {self._get_access_token()}"}
            response = get_with_retry(self._http(), url, headers=self._headers, **kwargs)
        return response

    def _principals(self, file: RemoteFile) -> tuple[str, ...] | None:
        """Chi vede il file su SharePoint/OneDrive. Illeggibile = nessuno (chiude)."""
        if not self.inherit_permissions:
            return None
        try:
            res = self._get(f"{self._drive_base()}/items/{file.id}/permissions")
        except Exception as error:
            _logger.warning("Permessi del file %s non leggibili: %s", file.id, error)
            self._uncertain_permissions = True
            return ()
        if res.status_code != 200:
            _logger.warning("Permessi del file %s non leggibili (HTTP %s)", file.id, res.status_code)
            self._uncertain_permissions = self._uncertain_permissions or is_transient(res)
            return ()
        return graph_permissions_to_principals(res.json().get("value", []))

    def _get_access_token(self) -> str:
        if not self.tenant_id or not self.client_id or not self.client_secret:
            raise ValueError("Credenziali Microsoft Graph incomplete (tenant_id, client_id, client_secret)")

        token_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        }
        with httpx.Client(timeout=15.0) as client:
            response = client.post(token_url, data=data)
            response.raise_for_status()
            token = response.json().get("access_token")
            if not token:
                raise ValueError("Risposta token Microsoft Graph non valida")
            return str(token)

    def _root_children(self) -> str:
        if self.folder_path:
            return f"{self._drive_base()}/root:/{quote(self.folder_path)}:/children"
        return f"{self._drive_base()}/root/children"

    def test_connection(self) -> tuple[bool, str]:
        # Si prova la cartella che verra' importata: chiedere solo i dati
        # dell'organizzazione riusciva anche con il drive sbagliato.
        if not self.drive_id:
            return False, "Manca l'ID del drive (drive_id): senza, Ermes non sa quale raccolta documenti leggere"
        try:
            res = self._get(self._root_children())
            if res.status_code == 200:
                return True, "Connessione a Microsoft Graph riuscita, cartella leggibile"
            if res.status_code == 404:
                return False, "Drive o cartella non trovati: controlla l'ID del drive e il percorso"
            return False, f"Errore Graph API: status {res.status_code}"
        except Exception as e:
            return False, f"Errore connessione Microsoft Graph: {e}"
        finally:
            self._close()

    @staticmethod
    def _to_file(item: dict[str, Any]) -> RemoteFile | None:
        name = str(item.get("name", ""))
        if "file" not in item or extension(name) not in SUPPORTED_EXTENSIONS:
            return None
        return RemoteFile(
            id=str(item.get("id", "")),
            name=name,
            media_type=str(item.get("file", {}).get("mimeType") or MEDIA_TYPES[extension(name)]),
            source_url=str(item.get("webUrl", "")),
            last_modified=str(item.get("lastModifiedDateTime", "")),
            version=str(item.get("eTag", "")),
            size=int(item.get("size") or 0),
            metadata={
                "size": item.get("size", 0),
                "etag": item.get("eTag", ""),
                "download_url": item.get("@microsoft.graph.downloadUrl", ""),
            },
        )

    def _list_files(self) -> list[RemoteFile]:
        files: list[RemoteFile] = []
        folders = [self._root_children()]
        first = True
        while folders:
            url = folders.pop()
            while url:
                res = self._get(url)
                if res.status_code != 200:
                    message = f"Elenco Microsoft 365 non riuscito (HTTP {res.status_code}): {res.text[:200]}"
                    if first:
                        raise ConnectorFetchError(message)
                    self._partial_listing(message)
                    break
                first = False
                body = res.json()
                for item in body.get("value", []):
                    if "folder" in item:
                        folders.append(f"{self._drive_base()}/items/{item.get('id', '')}/children")
                    elif file := self._to_file(item):
                        files.append(file)
                url = body.get("@odata.nextLink", "")
        return files

    def _download(self, file: RemoteFile) -> bytes:
        # L'indirizzo dell'elenco e' gia' autorizzato ma scade in fretta: se non
        # va si chiede il contenuto a Graph, che ne prepara uno nuovo.
        direct = file.metadata.get("download_url")
        if direct:
            response = get_with_retry(self._http(), direct)
            if response.status_code == 200:
                return response.content
        return self._content(self._get(f"{self._drive_base()}/items/{file.id}/content", follow_redirects=True))

    def fetch_delta(self, delta_token: str | None = None) -> DeltaSyncResult:
        """Sincronizzazione incrementale basata sulle API delta di Microsoft Graph.

        Estrae solo file creati/modificati o eliminati dall'ultima sincronizzazione.
        Con una cartella scelta fa una scansione completa: su SharePoint il
        delta esiste solo per il drive intero, e porterebbe dentro il resto.
        """
        if self.folder_path:
            documents = self.fetch_documents()
            return DeltaSyncResult(
                connector_type="microsoft_graph", updated_documents=documents, errors=list(self.errors)
            )
        self.errors = []
        self.listing = None
        try:
            return self._fetch_delta(delta_token)
        finally:
            self._close()

    def _fetch_delta(self, delta_token: str | None) -> DeltaSyncResult:
        base = f"{self._drive_base()}/root/delta"
        if delta_token and delta_token.startswith("http"):
            url = delta_token
        else:
            url = f"{base}?token={delta_token}" if delta_token else base

        # Lo stesso file puo' comparire piu' volte: vale l'ultima.
        items: dict[str, dict[str, Any]] = {}
        from_scratch = not delta_token
        next_link: str | None = None
        while url:
            res = self._get(url)
            if res.status_code == 410 and not from_scratch:
                # Segnalibro scaduto: si rilegge tutto il drive.
                items, from_scratch, url = {}, True, base
                continue
            if res.status_code != 200:
                return DeltaSyncResult(
                    connector_type="microsoft_graph",
                    updated_documents=[],
                    next_delta_token=delta_token,
                    errors=[f"Errore Graph Delta API ({res.status_code}): {res.text[:200]}"],
                )
            body = res.json()
            for item in body.get("value", []):
                items[str(item.get("id", ""))] = item
            url = body.get("@odata.nextLink", "")
            next_link = body.get("@odata.deltaLink") or next_link

        deleted = [item_id for item_id, item in items.items() if "@removed" in item or item.get("deleted")]
        gone = set(deleted)
        files = [f for i, item in items.items() if i not in gone and (f := self._to_file(item))]
        documents, errors, done = self._read_changes(files)
        if from_scratch:
            self.listing = ListingReport(seen_ids=frozenset(f.id for f in files), complete=True)
        return DeltaSyncResult(
            connector_type="microsoft_graph",
            updated_documents=documents,
            deleted_document_ids=deleted,
            next_delta_token=(next_link or delta_token) if done else delta_token,
            errors=errors,
        )
