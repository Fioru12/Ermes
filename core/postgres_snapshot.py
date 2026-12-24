"""Copia e ripristino del database PostgreSQL dentro il backup di Ermes.

Non usa pg_dump: non e' nell'immagine, e un archivio fatto da una versione
diversa dal server puo' non rientrare. Le tabelle passano con COPY in una sola
transazione, quindi la copia e' coerente anche con l'applicazione accesa.

Restano fuori le colonne che il database ricalcola da solo (`search_tsv`) e
`embedding_vector`, ricostruita da `embedding_json`: cosi' l'archivio rientra
anche su un server senza pgvector.
"""

from __future__ import annotations

import io
import json
import logging
import tarfile
import tempfile
from contextlib import closing
from typing import Any

from core.postgres_backend import connect, sync_vector_embeddings

logger = logging.getLogger(__name__)

PREFIX = "postgres/"
MANIFEST = PREFIX + "manifest.json"
_DERIVED_COLUMNS = {"embedding_vector"}
# Appartiene al codice installato, non ai dati: ripristinarla farebbe credere
# da rifare migrazioni gia' presenti nello schema.
_SKIPPED_TABLES = {"schema_migrations"}
_LOCK_TIMEOUT = "60s"
_BLOCK = 1024 * 1024
# In memoria fino a qui, poi su disco.
_SPOOL_BYTES = 32 * 1024 * 1024


def _tables(connection: Any) -> dict[str, list[str]]:
    """Le tabelle di Ermes con le colonne da copiare."""
    rows = connection.execute(
        """
        SELECT c.table_name, c.column_name
        FROM information_schema.columns c
        JOIN information_schema.tables t
          ON t.table_schema = c.table_schema AND t.table_name = c.table_name
        WHERE c.table_schema = current_schema() AND t.table_type = 'BASE TABLE' AND c.is_generated = 'NEVER'
        ORDER BY c.table_name, c.ordinal_position
        """
    ).fetchall()
    tables: dict[str, list[str]] = {}
    for row in rows:
        if row["table_name"] not in _SKIPPED_TABLES and row["column_name"] not in _DERIVED_COLUMNS:
            tables.setdefault(row["table_name"], []).append(row["column_name"])
    return tables


def _parents_first(connection: Any, names: list[str]) -> list[str]:
    """Ordina le tabelle in modo che ogni riga trovi gia' quelle a cui rimanda."""
    rows = connection.execute(
        """
        SELECT child.relname AS child, parent.relname AS parent
        FROM pg_constraint k
        JOIN pg_class child ON child.oid = k.conrelid
        JOIN pg_class parent ON parent.oid = k.confrelid
        WHERE k.contype = 'f' AND k.connamespace = current_schema()::regnamespace
        """
    ).fetchall()
    parents: dict[str, set[str]] = {name: set() for name in names}
    for row in rows:
        if row["child"] in parents and row["parent"] in parents and row["child"] != row["parent"]:
            parents[row["child"]].add(row["parent"])
    ordered: list[str] = []
    while parents:
        ready = sorted(name for name, needed in parents.items() if needed <= set(ordered))
        if not ready:
            raise ValueError(f"Riferimenti circolari fra le tabelle: {sorted(parents)}")
        ordered.extend(ready)
        for name in ready:
            del parents[name]
    return ordered


def _copy_sql(table: str, columns: list[str], direction: str) -> Any:
    from psycopg import sql

    return sql.SQL("COPY {} ({}) " + direction).format(
        sql.Identifier(table), sql.SQL(", ").join(sql.Identifier(column) for column in columns)
    )


def add_to_tar(tar: tarfile.TarFile, url: str) -> dict[str, int]:
    """Aggiunge il database all'archivio. Restituisce le righe per tabella."""
    counts: dict[str, int] = {}
    with closing(connect(url)) as connection:
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        tables = _tables(connection)
        for table, columns in tables.items():
            with tempfile.SpooledTemporaryFile(max_size=_SPOOL_BYTES) as spool, connection.cursor() as cursor:
                with cursor.copy(_copy_sql(table, columns, "TO STDOUT")) as copy:
                    for block in copy:
                        spool.write(block)
                counts[table] = cursor.rowcount
                info = tarfile.TarInfo(f"{PREFIX}{table}.copy")
                info.size = spool.tell()
                spool.seek(0)
                tar.addfile(info, spool)
        connection.rollback()
    manifest = json.dumps({"tables": tables, "rows": counts}, indent=2).encode()
    info = tarfile.TarInfo(MANIFEST)
    info.size = len(manifest)
    tar.addfile(info, io.BytesIO(manifest))
    return counts


def restore_from_tar(tar: tarfile.TarFile, url: str) -> dict[str, int]:
    """Rimette il database com'era. Tutto o niente: se fallisce, resta quello di prima."""
    from psycopg import sql

    member = tar.extractfile(MANIFEST)
    if member is None:
        raise ValueError("Archivio senza l'indice del database PostgreSQL")
    manifest = json.loads(member.read())
    saved: dict[str, list[str]] = manifest["tables"]
    with closing(connect(url)) as connection:
        try:
            # Se qualcuno tiene occupata una tabella si rinuncia, non si aspetta per sempre.
            connection.execute(f"SET LOCAL lock_timeout = '{_LOCK_TIMEOUT}'")
            current = _tables(connection)
            for table, columns in saved.items():
                unknown = set(columns) - set(current.get(table, []))
                if unknown:
                    raise ValueError(
                        f"L'archivio contiene {table} ({', '.join(sorted(unknown))}), che questo database non ha: "
                        "avvia prima la versione di Ermes che l'ha creato, o una piu' recente"
                    )
            generation = connection.execute(
                "SELECT COALESCE(MAX(generation), 0) AS value FROM search_cache_generations"
            ).fetchone()["value"]
            connection.execute(
                sql.SQL("TRUNCATE {} CASCADE").format(sql.SQL(", ").join(sql.Identifier(name) for name in saved))
            )
            for table in _parents_first(connection, list(saved)):
                source = tar.extractfile(f"{PREFIX}{table}.copy")
                if source is None:
                    raise ValueError(f"Archivio incompleto: manca la tabella {table}")
                with connection.cursor() as cursor:
                    with cursor.copy(_copy_sql(table, saved[table], "FROM STDIN")) as copy:
                        while block := source.read(_BLOCK):
                            copy.write(block)
                    if cursor.rowcount != manifest["rows"][table]:
                        raise ValueError(f"Archivio incompleto: {table} ha {cursor.rowcount} righe")
            # Le altre istanze hanno in memoria ricerche sui dati di prima: un
            # numero mai usato le fa rifare.
            connection.execute(
                "UPDATE search_cache_generations SET generation = generation + %s", (int(generation) + 1,)
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        _rebuild_vectors(connection)
    return dict(manifest["rows"])


def _rebuild_vectors(connection: Any) -> None:
    present = connection.execute(
        "SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() "
        "AND table_name = 'document_chunks' AND column_name = 'embedding_vector'"
    ).fetchone()
    connection.rollback()
    while present and sync_vector_embeddings(connection):
        pass
