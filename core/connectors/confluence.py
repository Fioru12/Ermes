"""core/connectors/confluence.py
Atlassian Confluence Enterprise Cloud Connector with incremental Delta Sync.
Supports Confluence Cloud REST API (v2 / v1).
"""

from __future__ import annotations

import base64
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from core.connectors.base import (
    BaseConnector,
    ConnectorFetchError,
    DeltaSyncResult,
    ListingReport,
    RemoteDocument,
)
from core.connectors.listing import get_with_retry

_logger = logging.getLogger(__name__)

_TOKEN_FORMAT = "%Y-%m-%d %H:%M"


class ConfluenceConnector(BaseConnector):
    """Connettore per Atlassian Confluence Cloud con sincronizzazione incrementale basata su CQL."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.base_url = config.get("base_url", "").rstrip("/")
        self.username = config.get("username", "").strip()
        self.api_token = config.get("api_token", "").strip()
        self.space_key = config.get("space_key", "").strip()

    def _get_headers(self) -> dict[str, str]:
        if not self.base_url or not self.username or not self.api_token:
            raise ValueError("Configurazione Confluence incompleta (base_url, username, api_token)")
        raw_auth = f"{self.username}:{self.api_token}".encode()
        encoded = base64.b64encode(raw_auth).decode("ascii")
        return {
            "Authorization": f"Basic {encoded}",
            "Accept": "application/json",
        }

    def test_connection(self) -> tuple[bool, str]:
        try:
            headers = self._get_headers()
            url = f"{self.base_url}/wiki/rest/api/space/{self.space_key}" if self.space_key else f"{self.base_url}/wiki/rest/api/space"
            with httpx.Client(timeout=10.0) as client:
                res = client.get(url, headers=headers)
                if res.status_code == 200:
                    return True, "Connessione a Confluence riuscita"
                return False, f"Errore Confluence API ({res.status_code}): {res.text[:200]}"
        except Exception as e:
            return False, f"Errore connessione Confluence: {e}"

    def source_key(self) -> str:
        return f"confluence:{self.base_url}:{self.space_key}"

    def legacy_source_key(self) -> str | None:
        return self.__class__.__name__

    def _search_pages(self, cql: str) -> tuple[list[RemoteDocument], str]:
        """Le pagine trovate e l'errore che ha interrotto l'elenco ("" se e' completo)."""
        headers = self._get_headers()
        docs: list[RemoteDocument] = []
        url = f"{self.base_url}/wiki/rest/api/content/search?cql={cql}&expand=body.storage,version,history&limit=50"

        with httpx.Client(timeout=30.0) as client:
            while url:
                res = get_with_retry(client, url, headers=headers)
                if res.status_code != 200:
                    return docs, f"Elenco Confluence non riuscito (HTTP {res.status_code}): {res.text[:200]}"

                body = res.json()
                for item in body.get("results", []):
                    page_id = str(item.get("id", ""))
                    title = str(item.get("title", f"Confluence Page {page_id}"))
                    storage_body = item.get("body", {}).get("storage", {}).get("value", "")
                    links = item.get("_links", {})
                    docs.append(
                        RemoteDocument(
                            id=page_id,
                            name=f"{title}.html",
                            content=storage_body.encode("utf-8"),
                            media_type="text/html",
                            source_url=f"{self.base_url}/wiki{links.get('webui', '')}",
                            last_modified=str(item.get("version", {}).get("when", "")),
                            metadata={"page_id": page_id, "space": self.space_key},
                        )
                    )

                next_link = body.get("_links", {}).get("next")
                url = "" if not next_link else f"{self.base_url}{next_link}" if next_link.startswith("/") else next_link
        return docs, ""

    def fetch_documents(self) -> list[RemoteDocument]:
        self.listing = None
        self.errors = []
        docs, error = self._search_pages(
            f"space = '{self.space_key}' and type = page" if self.space_key else "type = page"
        )
        if error and not docs:
            raise ConnectorFetchError(error)
        if error:
            self.errors.append(error)
        # Un elenco completo ma vuoto puo' essere uno spazio a cui e' stato
        # tolto l'accesso: non si svuota la biblioteca per questo.
        self.listing = ListingReport(seen_ids=frozenset(d.id for d in docs), complete=not error and bool(docs))
        return docs

    def fetch_delta(self, delta_token: str | None = None) -> DeltaSyncResult:
        """Sincronizzazione incrementale Confluence basata su timestamp CQL (`lastModified > '...'`)."""
        now_iso = datetime.now(UTC).strftime(_TOKEN_FORMAT)
        if delta_token:
            # Confluence legge l'orario nel fuso dell'utente, Ermes lo scrive in
            # UTC: un giorno di margine evita di saltare delle modifiche. Le
            # pagine gia' importate si riconoscono dal contenuto.
            try:
                since = (datetime.strptime(delta_token, _TOKEN_FORMAT).replace(tzinfo=UTC) - timedelta(days=1)).strftime(_TOKEN_FORMAT)
            except ValueError:
                since = delta_token
            space_filter = f"space = '{self.space_key}' and " if self.space_key else ""
            docs, error = self._search_pages(f"{space_filter}type = page and lastModified > '{since}'")
            errors = [error] if error else []
        else:
            docs = self.fetch_documents()
            errors = list(self.errors)

        return DeltaSyncResult(
            connector_type="confluence",
            updated_documents=docs,
            # Con un elenco interrotto il segnalibro non avanza: le pagine
            # mancanti si perderebbero per sempre.
            next_delta_token=delta_token if errors else now_iso,
            errors=errors,
        )
