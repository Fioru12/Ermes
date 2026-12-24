"""Protezioni che si potevano aggirare senza volerlo (24 dicembre 2026)."""

import re
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

import config
import core.encryption as encryption
import core.retention_engine as retention
import core.storage_provider as storage_module
from api import app
from api.auth import _verify_api_key
from api.libraries import get_library_store
from config.validation import check_configuration
from core.folder_importer import scan_import_source
from core.library_store import LegalHoldError, LibraryStore

ROOT = Path(__file__).resolve().parents[1]
CAPO = {"username": "capo", "role": "editor"}
MARIO = {"username": "mario", "role": "editor"}


@pytest.fixture
def riservato(tmp_path, monkeypatch):
    """Un documento che solo "capo" puo' aprire, in una biblioteca dove anche "mario" scrive."""
    monkeypatch.setattr(retention, "_retention_engine", retention.RetentionEngine(tmp_path / "regole.db"))
    store = LibraryStore(tmp_path / "db.sqlite3")
    library = store.create_library("HR", owner_id="direttore")
    for name in ("capo", "mario", "anna"):
        store.set_library_member(library["id"], name, "editor")
    document = store.add_document(library["id"], "stipendi.txt", "text/plain", b"91234", "x/s.txt", chunks=["stipendio 91234"])
    store.set_document_acl(library["id"], document["id"], ["capo"])
    app.dependency_overrides[get_library_store] = lambda: store
    yield store, library["id"], document["id"]
    app.dependency_overrides.pop(get_library_store, None)
    app.dependency_overrides.pop(_verify_api_key, None)


def _client(actor):
    app.dependency_overrides[_verify_api_key] = lambda: actor
    return TestClient(app)


def test_an_excluded_editor_cannot_delete(riservato):
    store, library_id, document_id = riservato
    url = f"/api/libraries/{library_id}/documents/{document_id}"
    assert _client(MARIO).delete(url).status_code == 404
    assert store.get_document(library_id, document_id)
    assert _client(CAPO).delete(url).status_code == 204


def test_an_excluded_editor_cannot_replace_it_by_name(riservato):
    store, library_id, document_id = riservato
    files = {"file": ("stipendi.txt", b"contenuto di mario", "text/plain")}
    assert _client(MARIO).post(f"/api/libraries/{library_id}/documents", files=files).status_code == 409
    assert store.get_document(library_id, document_id)["version"] == 1


def test_erasing_the_only_allowed_person_does_not_open_the_document(riservato):
    store, library_id, document_id = riservato
    store.erase_user("capo", "admin")
    assert document_id not in [item["id"] for item in store.list_documents(library_id, MARIO)]
    assert [item["username"] for item in store.list_document_acl(library_id, document_id)] == ["admin"]


def test_erasing_one_of_many_just_removes_them(riservato):
    store, library_id, document_id = riservato
    store.set_document_acl(library_id, document_id, ["capo", "anna"])
    store.erase_user("capo", "admin")
    assert [item["username"] for item in store.list_document_acl(library_id, document_id)] == ["anna"]


def test_a_legal_hold_stops_every_deletion(riservato):
    store, library_id, document_id = riservato
    retention.get_retention_engine().set_document_legal_hold(library_id, document_id, True, "causa", "direttore")
    with pytest.raises(LegalHoldError):
        store.delete_document(library_id, document_id)
    direttore = {"username": "direttore", "role": "editor"}
    assert _client(direttore).delete(f"/api/libraries/{library_id}/documents/{document_id}").status_code == 409
    assert _client(direttore).delete(f"/api/libraries/{library_id}").status_code == 409
    reason = _client(MARIO).get(f"/api/retention/documents/{library_id}/{document_id}")
    assert reason.status_code == 404, "il motivo del blocco e' riservato quanto il documento"


def test_a_soft_deleted_document_no_longer_answers(riservato):
    store, library_id, document_id = riservato
    assert store.search_with_profile(library_id, "stipendio", actor=CAPO)[0]
    store.mark_document_status(library_id, document_id, "soft_deleted")
    assert not store.search_with_profile(library_id, "stipendio", actor=None)[0]
    assert document_id not in [item["id"] for item in store.list_documents(library_id, CAPO)]


@pytest.fixture
def cifrato(tmp_path, monkeypatch):
    cfg = config.cfg.replace(BASE_DIR=str(tmp_path), STORAGE_ENCRYPTION_ENABLED=True, STORAGE_ENCRYPTION_KEY="k" * 32)
    monkeypatch.setattr(storage_module, "cfg", cfg)
    monkeypatch.setattr(encryption, "cfg", cfg)
    return cfg


def test_files_imported_from_a_folder_are_encrypted_too(cifrato, tmp_path):
    shared = tmp_path / "condivisa"
    shared.mkdir()
    (shared / "a.txt").write_text("dato riservato", encoding="utf-8")
    store = LibraryStore(tmp_path / "db.sqlite3")
    library = store.create_library("Rete")
    source = store.add_import_source(library["id"], str(shared), created_by="admin")

    result = scan_import_source(store, library["id"], source, cifrato.LIBRARY_STORAGE_DIR)

    assert result["imported"], result
    saved = [path.read_bytes() for path in Path(cifrato.LIBRARY_STORAGE_DIR).rglob("*") if path.is_file()]
    assert saved and all(content.startswith(b"ERM1") for content in saved)


def test_without_a_key_nothing_is_written_but_old_files_still_open(cifrato, monkeypatch):
    old = encryption.encrypt_document(b"vecchio", key=encryption._PUBLIC_LEGACY_KEY)
    assert encryption.decrypt_document(old) == b"vecchio"
    monkeypatch.setattr(encryption, "cfg", cifrato.replace(STORAGE_ENCRYPTION_KEY=""))
    assert encryption.decrypt_document(old) == b"vecchio"
    with pytest.raises(encryption.EncryptionKeyMissingError):
        encryption.encrypt_document(b"nuovo")


@pytest.mark.parametrize(
    "changes,setting",
    [
        ({"STORAGE_ENCRYPTION_ENABLED": True, "STORAGE_ENCRYPTION_KEY": ""}, "ERMES_STORAGE_ENCRYPTION_KEY"),
        ({"STORAGE_BACKEND": "azure"}, "ERMES_STORAGE_BACKEND"),
    ],
)
def test_a_protection_that_cannot_work_stops_the_start(changes, setting):
    problems = check_configuration(config.cfg.replace(**changes))
    assert any(item.severity == "fatal" and item.setting == setting for item in problems)


def test_the_env_file_reaches_the_containers():
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    names = {name: {line.split("=")[0] for line in services[name]["environment"]} for name in ("app", "worker")}
    for name in names:
        assert services[name]["env_file"] == [{"path": ".env", "required": False}], name
    assert names["worker"] <= names["app"], "il worker scrive dove l'app non legge"


def test_the_helm_chart_keeps_the_data():
    templates = ROOT / "deploy" / "helm" / "ermes-knowledge" / "templates"
    mounted = re.search(r'range list ([^}]+)}}', (templates / "_helpers.tpl").read_text(encoding="utf-8")).group(1)
    assert {"data", "storage", "security", "logs", "backups"} <= set(re.findall(r'"(\w+)"', mounted))
    for name in ("deployment.yaml", "worker-deployment.yaml"):
        text = (templates / name).read_text(encoding="utf-8")
        assert "ermes-knowledge.volumeMounts" in text and "ermes-knowledge.volumes" in text


def test_the_s3_service_does_not_start_open_to_everyone():
    """Senza credenziali SeaweedFS accetta chiunque."""
    service = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]["seaweedfs"]
    script = service["entrypoint"][-1]
    assert '[ -z "$$AWS_ACCESS_KEY_ID" ] || [ -z "$$AWS_SECRET_ACCESS_KEY" ]' in script and "exit 1" in script
    assert "-ip.bind=127.0.0.1" in script, "le porte interne non hanno password"


def test_a_missing_bucket_is_created_on_the_first_file():
    class MissingBucketError(Exception):
        response = {"Error": {"Code": "NoSuchBucket"}}

    class Client:
        def __init__(self):
            self.buckets, self.objects = set(), {}

        def head_bucket(self, Bucket):  # noqa: N803
            if Bucket not in self.buckets:
                raise MissingBucketError

        def create_bucket(self, Bucket):  # noqa: N803
            self.buckets.add(Bucket)

        def put_object(self, Bucket, Key, Body):  # noqa: N803
            self.head_bucket(Bucket)
            self.objects[Key] = Body

    provider = storage_module.S3StorageProvider("documenti")
    provider._client = Client()
    provider.save("a/b.txt", b"x")
    assert provider._client.objects == {"a/b.txt": b"x"}
