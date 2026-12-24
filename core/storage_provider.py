"""Astrazione dello storage degli oggetti (file originali dei documenti).

Supporta sia il filesystem locale (default) sia lo storage compatibile S3 (MinIO / AWS S3 / Cloudflare R2).
Disaccoppia la memorizzazione dei file originali dal singolo nodo, permettendo la scalabilità orizzontale.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from config import cfg

_logger = logging.getLogger(__name__)


class StorageProvider(ABC):
    """Interfaccia astratta per il salvataggio e recupero dei file originali."""

    @abstractmethod
    def save(self, storage_path: str, content: bytes) -> str:
        """Salva il contenuto e restituisce il percorso o chiave normalizzata."""
        pass

    @abstractmethod
    def get(self, storage_path: str) -> bytes:
        """Legge e restituisce il contenuto binario del file."""
        pass

    @abstractmethod
    def delete(self, storage_path: str) -> bool:
        """Elimina il file dallo storage. Restituisce True se eliminato, False se inesistente."""
        pass

    @abstractmethod
    def exists(self, storage_path: str) -> bool:
        """Verifica se il file esiste nello storage."""
        pass

    def get_url(self, storage_path: str, expires_seconds: int = 3600) -> str | None:
        """Restituisce un URL pre-firmato o diretto per il download, o None se non applicabile."""
        return None

    @abstractmethod
    def check_health(self) -> tuple[bool, str]:
        """Verifica la disponibilità e lo stato di salute dello storage."""
        pass


class LocalStorageProvider(StorageProvider):
    """Implementazione su filesystem locale con protezioni anti-traversal e scritture atomiche."""

    def __init__(self, root: str | Path | None = None) -> None:
        raw_root = str(root or getattr(cfg, "LIBRARY_STORAGE_DIR", "data/libraries"))
        self._root = Path(raw_root).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    @property
    def root(self) -> Path:
        return self._root

    def _resolve(self, storage_path: str) -> Path:
        clean = storage_path.replace("\\", "/").lstrip("/")
        resolved = (self._root / clean).resolve()
        try:
            resolved.relative_to(self._root)
        except ValueError:
            raise ValueError(f"Percorso illegale fuori dalla storage root: {storage_path}") from None
        return resolved

    def save(self, storage_path: str, content: bytes) -> str:
        dest = self._resolve(storage_path)
        dest.parent.mkdir(parents=True, exist_ok=True)

        # Scrittura atomica per evitare file corrotti o parziali
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
            tmp.write(content)
            tmp_path = Path(tmp.name)

        shutil.move(str(tmp_path), str(dest))
        return storage_path.replace("\\", "/").strip("/")

    def get(self, storage_path: str) -> bytes:
        path = self._resolve(storage_path)
        if not path.is_file():
            raise FileNotFoundError(f"File non trovato: {storage_path}")
        return path.read_bytes()

    def delete(self, storage_path: str) -> bool:
        try:
            path = self._resolve(storage_path)
            if path.is_file():
                path.unlink()
                return True
            return False
        except (ValueError, FileNotFoundError):
            return False

    def exists(self, storage_path: str) -> bool:
        try:
            return self._resolve(storage_path).is_file()
        except (ValueError, FileNotFoundError):
            return False

    def check_health(self) -> tuple[bool, str]:
        import os

        try:
            self._root.mkdir(parents=True, exist_ok=True)
            if not self._root.is_dir():
                return False, f"La cartella di storage non esiste: {self._root}"
            if not os.access(self._root, os.W_OK):
                return False, f"La cartella di storage non è scrivibile: {self._root}"
            return True, f"Storage locale pronto: {self._root}"
        except Exception as e:
            return False, f"Errore storage locale: {e}"


def _error_code(error: Exception) -> str:
    return str(getattr(error, "response", {}).get("Error", {}).get("Code", ""))


class S3StorageProvider(StorageProvider):
    """Implementazione per storage compatibile S3 (MinIO, AWS S3, Cloudflare R2, Ceph)."""

    def __init__(
        self,
        bucket_name: str,
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        region_name: str | None = None,
    ) -> None:
        self.bucket_name = bucket_name
        self.endpoint_url = endpoint_url
        self.access_key = access_key
        self.secret_key = secret_key
        self.region_name = region_name or "us-east-1"
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                import boto3  # type: ignore
                from botocore.config import Config  # type: ignore

                session = boto3.session.Session()
                self._client = session.client(
                    "s3",
                    endpoint_url=self.endpoint_url or None,
                    # Vuote = catena standard di boto3 (ruolo IAM, profilo).
                    aws_access_key_id=self.access_key or None,
                    aws_secret_access_key=self.secret_key or None,
                    region_name=self.region_name,
                    config=Config(signature_version="s3v4"),
                )
            except ImportError as e:
                raise RuntimeError(
                    "boto3 non è installato: installalo per usare lo storage backend S3."
                ) from e
        return self._client

    def ensure_bucket(self) -> None:
        """Crea il bucket se manca: un servizio appena installato non ne ha nessuno."""
        client = self._get_client()
        try:
            client.head_bucket(Bucket=self.bucket_name)
            return
        except Exception as error:
            if _error_code(error) not in {"404", "NoSuchBucket", "NotFound"}:
                raise
        options: dict[str, Any] = {}
        if self.region_name != "us-east-1":
            options["CreateBucketConfiguration"] = {"LocationConstraint": self.region_name}
        client.create_bucket(Bucket=self.bucket_name, **options)
        _logger.info("Creato il bucket S3 %s", self.bucket_name)

    def save(self, storage_path: str, content: bytes) -> str:
        key = storage_path.replace("\\", "/").strip("/")
        client = self._get_client()
        try:
            client.put_object(Bucket=self.bucket_name, Key=key, Body=content)
        except Exception as error:
            if _error_code(error) != "NoSuchBucket":
                raise
            # All'avvio di Ermes lo storage poteva non rispondere ancora.
            self.ensure_bucket()
            client.put_object(Bucket=self.bucket_name, Key=key, Body=content)
        return key

    def get(self, storage_path: str) -> bytes:
        key = storage_path.replace("\\", "/").strip("/")
        client = self._get_client()
        try:
            response = client.get_object(Bucket=self.bucket_name, Key=key)
            return bytes(response["Body"].read())
        except Exception as e:
            raise FileNotFoundError(f"Oggetto {key} non trovato in S3 bucket {self.bucket_name}: {e}") from e

    def delete(self, storage_path: str) -> bool:
        key = storage_path.replace("\\", "/").strip("/")
        client = self._get_client()
        try:
            client.delete_object(Bucket=self.bucket_name, Key=key)
            return True
        except Exception as e:
            _logger.warning("Cancellazione S3 fallita per %s: %s", key, e)
            return False

    def exists(self, storage_path: str) -> bool:
        key = storage_path.replace("\\", "/").strip("/")
        client = self._get_client()
        try:
            client.head_object(Bucket=self.bucket_name, Key=key)
            return True
        except Exception:
            return False

    def get_url(self, storage_path: str, expires_seconds: int = 3600) -> str | None:
        key = storage_path.replace("\\", "/").strip("/")
        client = self._get_client()
        try:
            url = client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket_name, "Key": key},
                ExpiresIn=expires_seconds,
            )
            return str(url)
        except Exception as e:
            _logger.warning("Generazione presigned URL fallita per %s: %s", key, e)
            return None

    def check_health(self) -> tuple[bool, str]:
        try:
            client = self._get_client()
            client.head_bucket(Bucket=self.bucket_name)
            return True, f"Bucket S3 raggiungibile: {self.bucket_name}"
        except Exception as e:
            return False, f"Bucket S3 non raggiungibile ({self.bucket_name}): {e}"


class EncryptedStorageProvider(StorageProvider):
    """Wrapper decorator che cifra i documenti a riposo con AES-256-GCM e decifra in lettura."""

    def __init__(self, underlying: StorageProvider, encryption_key: str | bytes | None = None) -> None:
        self.underlying = underlying
        self.encryption_key = encryption_key

    def save(self, storage_path: str, content: bytes) -> str:
        from core.encryption import encrypt_document

        encrypted = encrypt_document(content, key=self.encryption_key)
        return self.underlying.save(storage_path, encrypted)

    def get(self, storage_path: str) -> bytes:
        from core.encryption import decrypt_document

        raw = self.underlying.get(storage_path)
        return decrypt_document(raw, key=self.encryption_key)

    def delete(self, storage_path: str) -> bool:
        return self.underlying.delete(storage_path)

    def exists(self, storage_path: str) -> bool:
        return self.underlying.exists(storage_path)

    def get_url(self, storage_path: str, expires_seconds: int = 3600) -> str | None:
        # Se cifrato, il presigned URL diretto verso S3 restituirebbe ciphertext illeggibile;
        # ritorniamo None affinché il download passi sempre dal gateway applicativo che decifra.
        return None

    def check_health(self) -> tuple[bool, str]:
        return self.underlying.check_health()


def get_storage_provider(encrypted: bool | None = None, root: str | Path | None = None) -> StorageProvider:
    """Il provider configurato. `root` cambia la cartella solo per lo storage locale."""
    backend_type = getattr(cfg, "STORAGE_BACKEND", "local").lower()
    base_provider: StorageProvider
    if backend_type == "s3":
        bucket = getattr(cfg, "S3_BUCKET_NAME", "ermes-documents")
        endpoint = getattr(cfg, "S3_ENDPOINT_URL", None)
        access_key = getattr(cfg, "S3_ACCESS_KEY_ID", None)
        secret_key = getattr(cfg, "S3_SECRET_ACCESS_KEY", None)
        region = getattr(cfg, "S3_REGION", "us-east-1")
        base_provider = S3StorageProvider(
            bucket_name=bucket,
            endpoint_url=endpoint,
            access_key=access_key,
            secret_key=secret_key,
            region_name=region,
        )
    else:
        base_provider = LocalStorageProvider(root or getattr(cfg, "LIBRARY_STORAGE_DIR", None))

    is_encrypted = encrypted if encrypted is not None else bool(getattr(cfg, "STORAGE_ENCRYPTION_ENABLED", False))
    if is_encrypted:
        return EncryptedStorageProvider(base_provider)
    return base_provider


def ensure_storage_ready() -> None:
    """Prepara lo storage all'avvio. Se non risponde lo dice `/health`, non si blocca."""
    provider = get_storage_provider(encrypted=False)
    if isinstance(provider, S3StorageProvider):
        try:
            provider.ensure_bucket()
        except Exception as error:
            _logger.error("Storage S3 non pronto (bucket %s): %s", provider.bucket_name, error)
