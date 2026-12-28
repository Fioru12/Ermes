"""
core/connectors/s3_bucket.py
Amazon S3 / MinIO / Cloudflare R2 Bucket Connector for Ermes Knowledge.
Scans S3 buckets for supported documents and syncs them into libraries.
"""

from __future__ import annotations

import logging
import mimetypes
from pathlib import PurePosixPath
from typing import Any

from core.connectors.base import ConnectorFetchError
from core.connectors.listing import MEDIA_TYPES, SUPPORTED_EXTENSIONS, ListingConnector, RemoteFile, extension

_logger = logging.getLogger(__name__)


class S3BucketConnector(ListingConnector):
    """Connettore per scansione ed estrazione da bucket compatibili S3 (AWS S3, MinIO, Cloudflare R2).

    Configurazione richiesta:
    - bucket_name: nome del bucket
    - endpoint_url: opzionale (es. 'http://localhost:9000' per MinIO)
    - access_key: AWS Access Key / MinIO user
    - secret_key: AWS Secret Key / MinIO password
    - prefix: prefisso/sottocartella remota (default: '')
    - region_name: regione (default: 'us-east-1')
    - max_files: numero massimo di file per scansione (default: 0, nessun limite)
    - extensions: lista estensioni ammesse
    """

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.bucket_name = config.get("bucket_name", "").strip()
        self.endpoint_url = config.get("endpoint_url") or None
        self.access_key = config.get("access_key") or None
        self.secret_key = config.get("secret_key") or None
        self.prefix = config.get("prefix", "").strip().lstrip("/")
        self.region_name = config.get("region_name", "us-east-1")
        self.allowed_extensions = set(config.get("extensions", list(SUPPORTED_EXTENSIONS)))
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                import boto3  # type: ignore
                from botocore.config import Config  # type: ignore

                session = boto3.session.Session()
                self._client = session.client(
                    "s3",
                    endpoint_url=self.endpoint_url,
                    aws_access_key_id=self.access_key,
                    aws_secret_access_key=self.secret_key,
                    region_name=self.region_name,
                    config=Config(signature_version="s3v4"),
                )
            except ImportError as exc:
                raise RuntimeError("boto3 non è installato nel runtime.") from exc
        return self._client

    def test_connection(self) -> tuple[bool, str]:
        if not self.bucket_name:
            return False, "Nome bucket S3 non specificato"
        try:
            client = self._get_client()
            client.head_bucket(Bucket=self.bucket_name)
            return True, f"Bucket S3 raggiungibile con successo ({self.bucket_name})"
        except Exception as exc:
            msg = str(exc)
            _logger.warning("Test connessione S3 fallito: %s", msg)
            return False, f"Impossibile raggiungere il bucket '{self.bucket_name}': {msg}"

    def source_key(self) -> str:
        return f"s3:{self.endpoint_url or ''}:{self.bucket_name}/{self.prefix}"

    def _list_files(self) -> list[RemoteFile]:
        ok, msg = self.test_connection()
        if not ok:
            raise ConnectorFetchError(msg)

        files: list[RemoteFile] = []
        paginate_kwargs: dict[str, Any] = {"Bucket": self.bucket_name}
        if self.prefix:
            paginate_kwargs["Prefix"] = self.prefix
        try:
            for page in self._get_client().get_paginator("list_objects_v2").paginate(**paginate_kwargs):
                for item in page.get("Contents", []):
                    key = item.get("Key", "")
                    ext = extension(key)
                    if not key or key.endswith("/") or ext not in self.allowed_extensions:
                        continue
                    modified = item.get("LastModified")
                    name = PurePosixPath(key).name
                    etag = item.get("ETag", "").strip('"')
                    files.append(
                        RemoteFile(
                            id=f"s3://{self.bucket_name}/{key}",
                            name=name,
                            media_type=MEDIA_TYPES.get(ext)
                            or mimetypes.guess_type(name)[0]
                            or "application/octet-stream",
                            source_url=f"s3://{self.bucket_name}/{key}",
                            last_modified=modified.isoformat() if hasattr(modified, "isoformat") else str(modified or ""),
                            version=etag,
                            size=int(item.get("Size") or 0),
                            metadata={"bucket": self.bucket_name, "key": key, "size": item.get("Size", 0), "etag": etag},
                        )
                    )
        except Exception as exc:
            self._partial_listing(f"Elenco del bucket S3 {self.bucket_name} interrotto: {exc}")
        return files

    def _download(self, file: RemoteFile) -> bytes:
        response = self._get_client().get_object(Bucket=self.bucket_name, Key=file.metadata["key"])
        return bytes(response["Body"].read())

    def _close(self) -> None:
        """Il client di boto3 si riusa: non va chiuso."""
