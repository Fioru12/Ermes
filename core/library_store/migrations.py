"""Numbered, idempotent schema migrations for SQLite and PostgreSQL (Passo 6.2).

Keeps a ``schema_migrations`` table recording every applied migration version
and timestamp so existing on-premise databases upgrade automatically without
data loss and never re-run already-applied steps.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    apply: Callable[[object, bool], None]


_MIGRATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL
)
"""


def _sqlite_columns(connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()}  # nosec B608


def _ensure_sqlite_column(connection, table: str, column: str, definition: str) -> None:
    if column not in _sqlite_columns(connection, table):
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")  # nosec B608


def _m001_initial_columns_and_versions(connection, is_postgres: bool) -> None:
    """Backfill legacy v0.1 columns and immutable document_versions snapshots."""
    if is_postgres:
        connection.execute(
            """
            INSERT INTO document_versions
                (document_id, version, filename, media_type, size_bytes, content_hash, storage_path, created_at)
            SELECT id, version, filename, media_type, size_bytes, content_hash, storage_path, created_at
            FROM documents
            ON CONFLICT (document_id, version) DO NOTHING
            """
        )
        return

    _ensure_sqlite_column(connection, "documents", "extracted_text", "TEXT NOT NULL DEFAULT ''")
    _ensure_sqlite_column(connection, "documents", "source_units", "INTEGER NOT NULL DEFAULT 0")
    _ensure_sqlite_column(connection, "document_chunks", "source_locator", "TEXT NOT NULL DEFAULT ''")
    _ensure_sqlite_column(connection, "document_chunks", "embedding_json", "TEXT NOT NULL DEFAULT ''")
    _ensure_sqlite_column(connection, "document_chunks", "embedding_model", "TEXT NOT NULL DEFAULT ''")
    _ensure_sqlite_column(connection, "ingestion_jobs", "attempts", "INTEGER NOT NULL DEFAULT 0")
    _ensure_sqlite_column(connection, "ingestion_jobs", "total_chunks", "INTEGER NOT NULL DEFAULT 0")
    _ensure_sqlite_column(connection, "ingestion_jobs", "processed_chunks", "INTEGER NOT NULL DEFAULT 0")
    _ensure_sqlite_column(connection, "ingestion_jobs", "dead_letter_reason", "TEXT NOT NULL DEFAULT ''")
    _ensure_sqlite_column(connection, "libraries", "owner_id", "TEXT NOT NULL DEFAULT 'system'")
    _ensure_sqlite_column(connection, "libraries", "assistant_mode", "TEXT NOT NULL DEFAULT 'evidence_only'")
    _ensure_sqlite_column(connection, "libraries", "assistant_provider", "TEXT NOT NULL DEFAULT ''")
    connection.execute(
        """
        INSERT OR IGNORE INTO document_versions
            (document_id, version, filename, media_type, size_bytes, content_hash, storage_path, created_at)
        SELECT id, version, filename, media_type, size_bytes, content_hash, storage_path, created_at
        FROM documents
        """
    )


def _m002_document_review_due(connection, is_postgres: bool) -> None:
    """Add ISO-8601 review_due column on documents (SQLite and PostgreSQL)."""
    if is_postgres:
        connection.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS review_due TEXT NOT NULL DEFAULT ''")
    else:
        _ensure_sqlite_column(connection, "documents", "review_due", "TEXT NOT NULL DEFAULT ''")


def _m003_sqlite_embedding_blob(connection, is_postgres: bool) -> None:
    """Add compact float32 embedding_blob column on SQLite document_chunks."""
    if not is_postgres:
        _ensure_sqlite_column(connection, "document_chunks", "embedding_blob", "BLOB")


def _m004_document_excluded(connection, is_postgres: bool) -> None:
    """Documenti conservati ma da non usare nelle risposte (voce C-09)."""
    if is_postgres:
        connection.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS excluded INTEGER NOT NULL DEFAULT 0")
    else:
        _ensure_sqlite_column(connection, "documents", "excluded", "INTEGER NOT NULL DEFAULT 0")


def _m005_remote_version(connection, is_postgres: bool) -> None:
    """Versione del file all'origine, per non riscaricare i file non cambiati."""
    if is_postgres:
        connection.execute(
            "ALTER TABLE connector_documents ADD COLUMN IF NOT EXISTS remote_version TEXT NOT NULL DEFAULT ''"
        )
    else:
        _ensure_sqlite_column(connection, "connector_documents", "remote_version", "TEXT NOT NULL DEFAULT ''")


def _m006_no_answer_hint(connection, is_postgres: bool) -> None:
    """Cosa consigliare quando la biblioteca non contiene la risposta (voce C-12)."""
    if is_postgres:
        connection.execute("ALTER TABLE libraries ADD COLUMN IF NOT EXISTS no_answer_hint TEXT NOT NULL DEFAULT ''")
    else:
        _ensure_sqlite_column(connection, "libraries", "no_answer_hint", "TEXT NOT NULL DEFAULT ''")


MIGRATIONS: tuple[Migration, ...] = (
    Migration(1, "initial_columns_and_versions", _m001_initial_columns_and_versions),
    Migration(2, "document_review_due", _m002_document_review_due),
    Migration(3, "sqlite_embedding_blob", _m003_sqlite_embedding_blob),
    Migration(4, "document_excluded", _m004_document_excluded),
    Migration(5, "connector_remote_version", _m005_remote_version),
    Migration(6, "library_no_answer_hint", _m006_no_answer_hint),
)


def _applied_versions(connection) -> set[int]:
    rows = connection.execute("SELECT version FROM schema_migrations").fetchall()
    result: set[int] = set()
    for row in rows:
        val = row["version"] if isinstance(row, dict) else row[0]
        result.add(int(val))
    return result


def current_schema_version(connection) -> int:
    """Return the highest applied migration version, or 0 if none recorded."""
    connection.execute(_MIGRATIONS_TABLE_SQL)
    applied = _applied_versions(connection)
    return max(applied) if applied else 0


def apply_migrations(
    connection,
    is_postgres: bool = False,
    migrations: tuple[Migration, ...] = MIGRATIONS,
) -> list[int]:
    """Apply all pending numbered migrations in order and return their version numbers."""
    connection.execute(_MIGRATIONS_TABLE_SQL)
    applied = _applied_versions(connection)
    newly_applied: list[int] = []
    now = datetime.now(UTC).isoformat()
    insert_sql = (
        "INSERT INTO schema_migrations (version, name, applied_at) VALUES (%s, %s, %s)"
        if is_postgres
        else "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)"
    )
    for migration in sorted(migrations, key=lambda m: m.version):
        if migration.version in applied:
            continue
        migration.apply(connection, is_postgres)
        connection.execute(insert_sql, (migration.version, migration.name, now))
        newly_applied.append(migration.version)
    return newly_applied
