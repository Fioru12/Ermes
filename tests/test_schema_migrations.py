"""Tests for numbered schema migrations on SQLite and PostgreSQL (Passo 6.2)."""

from __future__ import annotations

import sqlite3

from core.library_store import LibraryStore
from core.library_store.migrations import MIGRATIONS, Migration, apply_migrations, current_schema_version


def test_legacy_database_upgrades_without_losing_documents_acls_or_versions(tmp_path):
    """Vincolo obbligatorio Passo 6.2: un DB creato da una versione vecchia
    (senza schema_migrations, review_due, embedding_blob, owner_id) si aggiorna
    da solo conservando documenti, permessi e versioni.
    """
    db_path = tmp_path / "legacy_v01.sqlite3"
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE libraries (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                visibility TEXT NOT NULL DEFAULT 'private',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE documents (
                id TEXT PRIMARY KEY,
                library_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                media_type TEXT NOT NULL DEFAULT '',
                size_bytes INTEGER NOT NULL,
                content_hash TEXT NOT NULL,
                storage_path TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'ready',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE document_chunks (
                id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                ordinal INTEGER NOT NULL,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE document_acls (
                document_id TEXT NOT NULL,
                username TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (document_id, username)
            );
            INSERT INTO libraries VALUES ('lib-1', 'Qualita', 'Procedure', 'shared', '2026-01-01', '2026-01-01');
            INSERT INTO documents VALUES ('doc-1', 'lib-1', 'iso.pdf', 'application/pdf', 1200, 'abc123', 'iso.pdf', 1, 'ready', '2026-01-01', '2026-01-01');
            INSERT INTO document_chunks VALUES ('chk-1', 'doc-1', 0, 'Procedura ISO 9001 attiva.', '2026-01-01');
            INSERT INTO document_acls VALUES ('doc-1', 'alice', '2026-01-01');
            """
        )

    store = LibraryStore(database_path=db_path)
    assert store.schema_version() == MIGRATIONS[-1].version

    # Documents, ACLs, chunks, and backfilled versions must all survive intact
    doc = store.get_document("lib-1", "doc-1")
    assert doc["filename"] == "iso.pdf"
    assert doc["review_due"] == ""

    acl = store.list_document_acl("lib-1", "doc-1")
    assert [entry["username"] for entry in acl] == ["alice"]

    versions = store.list_document_versions("lib-1", "doc-1")
    assert len(versions) == 1
    assert versions[0]["version"] == 1
    assert versions[0]["content_hash"] == "abc123"

    chunks = store.get_document_chunks("lib-1", "doc-1")
    assert len(chunks) == 1
    assert "ISO 9001" in chunks[0]["text"]

    # New columns must exist
    with sqlite3.connect(db_path) as conn:
        chunk_cols = {r[1] for r in conn.execute("PRAGMA table_info(document_chunks)").fetchall()}
        assert "embedding_blob" in chunk_cols
        doc_cols = {r[1] for r in conn.execute("PRAGMA table_info(documents)").fetchall()}
        assert "review_due" in doc_cols
        applied = [r[0] for r in conn.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall()]
        assert applied == [m.version for m in MIGRATIONS]


def test_migrations_are_idempotent_and_support_new_versions(tmp_path):
    db_path = tmp_path / "idempotent.sqlite3"
    store = LibraryStore(database_path=db_path)
    expected_version = MIGRATIONS[-1].version
    assert store.schema_version() == expected_version

    # Re-running apply_migrations does nothing
    with sqlite3.connect(db_path) as conn:
        assert apply_migrations(conn, is_postgres=False) == []
        assert current_schema_version(conn) == expected_version

        # Adding a new future migration applies only that migration
        ran: list[int] = []
        extra = MIGRATIONS + (Migration(99, "future_test", lambda c, pg: ran.append(99)),)
        assert apply_migrations(conn, is_postgres=False, migrations=extra) == [99]
        assert ran == [99]
        assert current_schema_version(conn) == 99
        # Second run does not re-apply 99
        assert apply_migrations(conn, is_postgres=False, migrations=extra) == []
        assert ran == [99]


def test_apply_migrations_postgres_path():
    executed: list[tuple[str, object]] = []
    recorded_versions: list[dict] = []

    class FakeCursor:
        def __init__(self, rows):
            self._rows = rows

        def fetchall(self):
            return self._rows

    class FakePgConn:
        def execute(self, sql, params=None):
            executed.append((sql.strip(), params))
            if "SELECT version FROM schema_migrations" in sql:
                return FakeCursor(list(recorded_versions))
            if "INSERT INTO schema_migrations" in sql and params:
                recorded_versions.append({"version": params[0]})
            return FakeCursor([])

    conn = FakePgConn()
    applied = apply_migrations(conn, is_postgres=True)
    assert applied == [m.version for m in MIGRATIONS]
    assert any("ADD COLUMN IF NOT EXISTS review_due" in sql for sql, _ in executed)
    assert any("VALUES (%s, %s, %s)" in sql for sql, _ in executed)
    # Second call is a no-op
    assert apply_migrations(conn, is_postgres=True) == []
