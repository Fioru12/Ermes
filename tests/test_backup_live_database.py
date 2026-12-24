"""Backup e ripristino con l'app accesa.

Il database e' in modalita' WAL: le scritture recenti stanno nel file `-wal`.
Copiare solo il file principale produce un archivio che risulta riuscito e non
le contiene; il 9 dicembre 2026, con una lettura in corso, ne aveva salvate 0
su 20. Questi test usano un database vero con una connessione tenuta aperta.
"""

import sqlite3
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

import config
import core.backup_manager as backup_manager
from core.library_store import LibraryStore

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def istanza(tmp_path, monkeypatch):
    cfg = config.cfg.replace(BASE_DIR=str(tmp_path), BACKUP_DIR=str(tmp_path / "backups"))
    monkeypatch.setattr(backup_manager, "cfg", cfg)
    db = Path(cfg.LIBRARY_DB_PATH)
    assert db.is_relative_to(tmp_path)
    db.parent.mkdir(parents=True, exist_ok=True)
    store = LibraryStore(db)
    library = store.create_library("Prova")
    return tmp_path, db, store, library["id"]


def _add(store, library_id, first, last):
    for i in range(first, last):
        store.add_document(library_id, f"doc{i}.txt", "text/plain", f"testo {i}".encode(), f"p{i}", chunks=[f"t {i}"])


def _hold_a_read(db):
    """Come una ricerca in corso: impedisce di riversare il WAL nel file principale."""
    reader = sqlite3.connect(db)
    reader.execute("BEGIN")
    reader.execute("SELECT COUNT(*) FROM libraries").fetchone()
    return reader


def _count(db) -> int:
    connection = sqlite3.connect(db)
    try:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        return connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    finally:
        connection.close()


def _count_in_archive(archive, db, base, into) -> int:
    with tarfile.open(archive) as tar:
        tar.extractall(into, filter="data")
    return _count(into / db.relative_to(base))


def test_a_backup_taken_during_a_read_contains_the_latest_documents(istanza, tmp_path_factory):
    base, db, store, library_id = istanza
    reader = _hold_a_read(db)
    try:
        _add(store, library_id, 0, 20)
        result = backup_manager.create_backup("vivo")
    finally:
        reader.close()

    assert _count_in_archive(result["path"], db, base, tmp_path_factory.mktemp("estratto")) == 20


def test_restore_over_an_open_database_gives_exactly_the_backup(istanza):
    _, db, store, library_id = istanza
    _add(store, library_id, 0, 5)
    name = backup_manager.create_backup("cinque")["name"]
    reader = _hold_a_read(db)
    try:
        _add(store, library_id, 5, 20)
        backup_manager.restore_backup(name)
    finally:
        reader.close()

    assert _count(db) == 5


def test_a_failed_backup_leaves_no_archive_that_looks_valid(istanza, monkeypatch):
    def rotto(*args, **kwargs):
        raise sqlite3.DatabaseError("disco pieno")

    monkeypatch.setattr("core.sqlite_snapshot.snapshot", rotto)

    with pytest.raises(sqlite3.DatabaseError):
        backup_manager.create_backup("rotto")

    assert backup_manager.list_backups() == []


def test_what_stays_outside_the_archive_is_said(istanza, monkeypatch):
    nuovo = backup_manager.cfg.replace(STORAGE_BACKEND="s3", STORAGE_ENCRYPTION_ENABLED=True)
    monkeypatch.setattr(backup_manager, "cfg", nuovo)

    avvisi = " ".join(backup_manager.create_backup("s3")["warnings"])

    assert "S3" in avvisi and "ERMES_STORAGE_ENCRYPTION_KEY" in avvisi


def test_settings_in_data_are_saved_and_come_back(istanza):
    base, _, _, _ = istanza
    regole = base / "data" / "oidc_group_mappings.json"
    regole.write_text('{"mappings": []}', encoding="utf-8")
    nome = backup_manager.create_backup("regole")["name"]
    regole.unlink()

    backup_manager.restore_backup(nome)

    assert regole.read_text(encoding="utf-8") == '{"mappings": []}'


def test_an_archive_of_the_other_database_is_refused(istanza, monkeypatch):
    """Ripristinare solo i file lascerebbe il database di prima, dicendo "fatto"."""
    nome = backup_manager.create_backup("sqlite")["name"]
    monkeypatch.setattr(backup_manager, "cfg", backup_manager.cfg.replace(DATABASE_URL="postgresql://u:p@localhost:1/x"))

    with pytest.raises(ValueError, match="PostgreSQL"):
        backup_manager.restore_backup(nome)


def _cli(base, backup_dir, code):
    program = (
        f"import sys; sys.path.insert(0, r'{ROOT / 'scripts'}');"
        "from backup import BackupManager;"
        f"m = BackupManager(base_dir=r'{base}', backup_dir=r'{backup_dir}'); {code}"
    )
    done = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True, timeout=120, cwd=base)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def test_the_command_line_backup_saves_the_library_and_not_the_secrets(istanza, tmp_path_factory):
    base, db, store, library_id = istanza
    (base / "storage" / "libraries").mkdir(parents=True, exist_ok=True)
    (base / "storage" / "libraries" / "originale.txt").write_text("originale", encoding="utf-8")
    (base / ".env").write_text("ERMES_ADMIN_PASSWORD=finta", encoding="utf-8")
    out = tmp_path_factory.mktemp("cli")
    reader = _hold_a_read(db)
    try:
        _add(store, library_id, 0, 20)
        archive = _cli(base, out, "print(m.create_backup())").splitlines()[-1]
    finally:
        reader.close()

    with tarfile.open(archive) as tar:
        names = tar.getnames()
    assert "storage/libraries/originale.txt" in names
    assert ".env" not in names
    assert _count_in_archive(archive, db, base, tmp_path_factory.mktemp("estratto")) == 20

    _add(store, library_id, 20, 25)
    _cli(base, out, f"m.restore_backup(r'{archive}')")
    assert _count(db) == 20
