"""Tests for binary float32 vector storage, vectorized ranking, and pgvector wiring."""

from __future__ import annotations

import json
import math
import sqlite3
import time

import pytest

import config
import core.library_embeddings as le
from core.library_store import LibraryStore
from core.postgres_backend import enable_pgvector, search_chunks_vector


def test_encode_decode_vector_blob_roundtrip_and_size():
    vec = [0.125, -0.5, 0.75, 1.0, 0.0, -0.25] * 128  # 768 dims
    blob = le.encode_vector_blob(vec)
    assert len(blob) == len(vec) * 4  # 3072 bytes vs ~6000+ bytes JSON
    decoded = le.decode_vector_blob(blob)
    assert len(decoded) == len(vec)
    for a, b in zip(vec, decoded):
        assert math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6)


def test_rank_vector_candidates_handles_mixed_blob_json_and_fallback(monkeypatch):
    query = [1.0, 0.0, 0.0, 0.0]
    candidates = [
        ("c_exact_blob", le.encode_vector_blob([1.0, 0.0, 0.0, 0.0])),
        ("c_mid_json", json.dumps([0.7, 0.7, 0.0, 0.0])),
        ("c_low_blob", le.encode_vector_blob([0.0, 1.0, 0.0, 0.0])),
        ("c_bad_dim", le.encode_vector_blob([1.0, 0.0])),
        ("c_bad_json", "not-json"),
        ("c_empty", None),
    ]

    fast_result = le.rank_vector_candidates(query, candidates, top_k=5, min_score=0.5)
    assert [cid for cid, _ in fast_result] == ["c_exact_blob", "c_mid_json"]
    assert fast_result[0][1] == pytest.approx(1.0, abs=1e-5)
    assert fast_result[1][1] == pytest.approx(0.7071, abs=1e-3)

    # Verify identical results when NumPy is disabled (pure-Python fallback)
    monkeypatch.setattr(le, "_np", None)
    fallback_result = le.rank_vector_candidates(query, candidates, top_k=5, min_score=0.5)
    assert [cid for cid, _ in fallback_result] == [cid for cid, _ in fast_result]
    for (_, s1), (_, s2) in zip(fast_result, fallback_result):
        assert s1 == pytest.approx(s2, abs=1e-4)


def test_sqlite_store_writes_blob_and_searches_legacy_json_and_respects_acl(tmp_path, monkeypatch):
    db_path = tmp_path / "vector_test.sqlite3"
    store = LibraryStore(database_path=db_path)
    admin = {"username": "admin", "role": "admin"}
    reader = {"username": "alice", "role": "reader"}

    lib = store.create_library("Policy", "Test", visibility="shared", owner_id="admin")
    lib_id = lib["id"]

    # Document 1: visible to everyone, stored with new binary blob
    doc1 = store.add_document(
        lib_id,
        "ferie.txt",
        "text/plain",
        b"Testo sulle vacanze estive.",
        "ferie.txt",
        chunks=[("Testo sulle vacanze estive.", "Pag. 1")],
    )
    store.store_chunk_embeddings(lib_id, doc1["id"], [[1.0, 0.0, 0.0, 0.0]], config.cfg.EMBED_MODEL_ID)

    # Document 2: legacy row with ONLY embedding_json (embedding_blob IS NULL)
    doc2 = store.add_document(
        lib_id,
        "legacy.txt",
        "text/plain",
        b"Vecchio documento senza blob.",
        "legacy.txt",
        chunks=[("Vecchio documento senza blob.", "Pag. 1")],
    )
    store.store_chunk_embeddings(lib_id, doc2["id"], [[0.8, 0.6, 0.0, 0.0]], config.cfg.EMBED_MODEL_ID)
    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE document_chunks SET embedding_blob = NULL WHERE document_id = ?", (doc2["id"],))
        blob_row = conn.execute(
            "SELECT embedding_blob FROM document_chunks WHERE document_id = ?", (doc1["id"],)
        ).fetchone()
        assert blob_row is not None and isinstance(blob_row[0], bytes) and len(blob_row[0]) == 16

    # Document 3: restricted to admin only (hidden from alice)
    doc3 = store.add_document(
        lib_id,
        "segreto.txt",
        "text/plain",
        b"Documento riservato.",
        "segreto.txt",
        chunks=[("Documento riservato.", "Pag. 1")],
        allowed_usernames=["admin"],
    )
    store.store_chunk_embeddings(lib_id, doc3["id"], [[1.0, 0.0, 0.0, 0.0]], config.cfg.EMBED_MODEL_ID)

    monkeypatch.setattr(config, "cfg", config.cfg.replace(LIBRARY_SEMANTIC_SEARCH_ENABLED=True, RERANKER_ENABLED=False))
    monkeypatch.setattr("core.library_store.search.cfg", config.cfg)
    monkeypatch.setattr("core.library_store.search.embed_texts", lambda texts: [[1.0, 0.0, 0.0, 0.0]])

    # Alice sees doc1 (blob) and doc2 (legacy json), NEVER doc3 (ACL hidden)
    results_alice, profile = store.search_with_profile(lib_id, "domanda totalmente parafrasata", limit=5, actor=reader)
    assert profile["semantic_used"] is True
    returned_docs = [r["document_id"] for r in results_alice]
    assert doc1["id"] in returned_docs
    assert doc2["id"] in returned_docs
    assert doc3["id"] not in returned_docs

    # Admin sees all three
    results_admin, _ = store.search_with_profile(lib_id, "domanda totalmente parafrasata", limit=5, actor=admin)
    assert doc3["id"] in [r["document_id"] for r in results_admin]


def test_pgvector_helpers_sql_and_enable_behavior():
    executed: list[tuple[str, object]] = []

    class FakeCursor:
        def fetchall(self):
            return [{"id": "c1", "document_id": "d1", "ordinal": 0, "text": "t", "source_locator": "", "score": 0.91}]

    class FakeConn:
        def __init__(self):
            self.committed = False
            self.rolled_back = False

        def execute(self, sql, params=None):
            executed.append((sql, params))
            return FakeCursor()

        def commit(self):
            self.committed = True

        def rollback(self):
            self.rolled_back = True

    conn = FakeConn()
    assert enable_pgvector(conn) is True
    assert conn.committed is True
    # Variable-dimension vector does not attempt fixed-dim HNSW index creation
    assert all("USING hnsw" not in sql for sql, _ in executed)

    executed.clear()
    assert enable_pgvector(conn, vector_dim=768) is True
    assert any("USING hnsw" in sql for sql, _ in executed)

    executed.clear()
    rows = search_chunks_vector(conn, "lib-1", [0.1, 0.2], top_k=10, exclude_document_ids=["secret-doc"])
    assert len(rows) == 1
    sql_sent, params_sent = executed[0]
    assert "NOT (c.document_id = ANY(%(exclude_doc_ids)s))" in sql_sent
    assert params_sent["exclude_doc_ids"] == ["secret-doc"]


def test_vector_ranking_speed_on_10k_chunks():
    """Sanity check: scoring 10,000 x 768-dim float32 blobs stays well under 1 second."""
    if le._np is None:
        pytest.skip("NumPy not installed")
    rng = le._np.random.default_rng(42)
    mat = rng.standard_normal((10_000, 768), dtype=le._np.float32)
    candidates = [(f"c{i}", mat[i].tobytes()) for i in range(10_000)]
    query = rng.standard_normal(768, dtype=le._np.float32).tolist()

    start = time.perf_counter()
    top = le.rank_vector_candidates(query, candidates, top_k=200, min_score=0.0)
    elapsed_ms = (time.perf_counter() - start) * 1000
    assert len(top) == 200
    assert elapsed_ms < 1000.0
