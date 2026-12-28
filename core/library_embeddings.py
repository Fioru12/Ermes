"""Optional local embeddings for the library retrieval path.

The module deliberately supports only the configured Ollama endpoint. Failure
is normal in a lightweight install and callers must retain keyword retrieval.
"""

from __future__ import annotations

import array
import json
import logging
import math
import re
import sys
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

from config import cfg

try:
    import numpy as _np
except ImportError:  # pragma: no cover - optional acceleration
    _np = None  # type: ignore[assignment]

_logger = logging.getLogger("ermes.embeddings")

# Una domanda ha un utente che aspetta; un gruppo di passaggi no. Con lo stesso
# limite di 10 secondi un PC senza scheda grafica non finiva mai un gruppo, e il
# documento restava senza vettori pur risultando pronto.
_QUERY_TIMEOUT_SECONDS = 10.0
_BATCH_TIMEOUT_SECONDS = 180.0
_BATCH_SIZE = 16


def encode_vector_blob(vector: Sequence[float]) -> bytes:
    """Pack a float vector into compact little-endian IEEE-754 float32 bytes."""
    buf = array.array("f", vector)
    if sys.byteorder != "little":
        buf.byteswap()
    return buf.tobytes()


def decode_vector_blob(blob: bytes | bytearray | memoryview) -> list[float]:
    """Unpack little-endian IEEE-754 float32 bytes back into Python floats."""
    buf = array.array("f")
    buf.frombytes(bytes(blob))
    if sys.byteorder != "little":
        buf.byteswap()
    return list(buf)


def format_chunk_for_embedding(text: str, filename: str = "", locator: str = "") -> str:
    """Arricchisce il testo passato all'embedding con titolo documento e sezione (C-03).

    L'estratto salvato in ``document_chunks.text`` e mostrato all'utente resta
    invariato: il contesto entra solo nel vettore. Spento di default finche'
    ``ERMES_CONTEXTUAL_EMBEDDINGS=1`` non viene abilitato.
    """
    if not getattr(cfg, "CONTEXTUAL_EMBEDDINGS_ENABLED", False):
        return text
    parts: list[str] = []
    if filename:
        stem = Path(filename).stem
        clean_title = re.sub(r"[-_]+", " ", stem).strip()
        if clean_title:
            parts.append(f"Documento: {clean_title}")
    clean_locator = locator.strip()
    if clean_locator:
        parts.append(clean_locator)
    if not parts:
        return text
    header = " — ".join(parts)
    return f"{header}\n{text}"


def cosine_similarity(left: Iterable[float], right: Iterable[float]) -> float:
    left_values, right_values = list(left), list(right)
    if len(left_values) != len(right_values) or not left_values:
        return 0.0
    numerator = sum(a * b for a, b in zip(left_values, right_values))
    denominator = math.sqrt(sum(a * a for a in left_values)) * math.sqrt(sum(b * b for b in right_values))
    return numerator / denominator if denominator else 0.0


def rank_vector_candidates(
    query: Sequence[float],
    candidates: Sequence[tuple[str, bytes | bytearray | memoryview | str | Sequence[float] | None]],
    top_k: int = 200,
    min_score: float = 0.0,
) -> list[tuple[str, float]]:
    """Score candidate vectors against `query` and return the top-K `(id, score)` pairs.

    Uses a single NumPy float32 BLAS dot-product when NumPy is installed, and falls
    back cleanly to pure-Python cosine similarity otherwise. Accepts both binary
    `float32` blobs (`embedding_blob`) and legacy JSON/list embeddings.
    """
    if not query or not candidates or top_k <= 0:
        return []

    dim = len(query)
    if _np is not None:
        q_vec = _np.asarray(query, dtype="<f4")
        q_norm = float(_np.linalg.norm(q_vec))
        if q_norm == 0.0:
            return []
        q_unit = q_vec / q_norm

        ids: list[str] = []
        vecs: list[Any] = []
        expected_bytes = dim * 4
        for cid, raw in candidates:
            if raw is None or raw == "":
                continue
            if isinstance(raw, (bytes, bytearray, memoryview)):
                if len(raw) != expected_bytes:
                    continue
                vecs.append(_np.frombuffer(raw, dtype="<f4"))
                ids.append(cid)
            else:
                try:
                    parsed = json.loads(raw) if isinstance(raw, str) else raw
                    if not isinstance(parsed, (list, tuple)) or len(parsed) != dim:
                        continue
                    vecs.append(_np.asarray(parsed, dtype="<f4"))
                    ids.append(cid)
                except (ValueError, TypeError):
                    continue

        if not vecs:
            return []

        matrix = _np.vstack(vecs)
        norms = _np.linalg.norm(matrix, axis=1)
        valid = norms > 0
        scores = _np.zeros(len(ids), dtype=_np.float32)
        if _np.any(valid):
            scores[valid] = (matrix[valid] @ q_unit) / norms[valid]

        mask = scores >= min_score
        if not _np.any(mask):
            return []
        passing_idx = _np.flatnonzero(mask)
        if len(passing_idx) > top_k:
            part = _np.argpartition(-scores[passing_idx], top_k)[:top_k]
            passing_idx = passing_idx[part]
        order = passing_idx[_np.argsort(-scores[passing_idx])]
        return [(ids[int(i)], max(0.0, float(scores[int(i)]))) for i in order]

    # Pure-Python fallback when NumPy is unavailable
    scored: list[tuple[str, float]] = []
    for cid, raw in candidates:
        if raw is None or raw == "":
            continue
        vec: list[float] | None = None
        if isinstance(raw, (bytes, bytearray, memoryview)):
            if len(raw) == dim * 4:
                vec = decode_vector_blob(raw)
        elif isinstance(raw, str):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list) and len(parsed) == dim:
                    vec = parsed
            except (ValueError, TypeError):
                vec = None
        elif isinstance(raw, (list, tuple)) and len(raw) == dim:
            vec = list(raw)
        if not vec:
            continue
        score = max(0.0, cosine_similarity(query, vec))
        if score >= min_score:
            scored.append((cid, score))
    scored.sort(key=lambda item: -item[1])
    return scored[:top_k]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a small batch locally, returning [] when semantic mode is unavailable."""
    if not cfg.LIBRARY_SEMANTIC_SEARCH_ENABLED or not texts:
        return []
    try:
        import httpx
    except ImportError:
        return []
    base_url = cfg.OLLAMA_HOST.rstrip("/")
    try:
        response = httpx.post(
            f"{base_url}/api/embed",
            json={"model": cfg.EMBED_MODEL_ID, "input": texts},
            timeout=_QUERY_TIMEOUT_SECONDS if len(texts) == 1 else _BATCH_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        embeddings: list[list[float]] = response.json().get("embeddings", [])
        if len(embeddings) == len(texts) and all(isinstance(item, list) for item in embeddings):
            return embeddings
        _logger.warning("Il modello di embedding ha restituito %d vettori per %d testi", len(embeddings), len(texts))
    except (httpx.HTTPError, ValueError, TypeError) as error:
        _logger.warning("Embedding non riuscito (%d testi): %s", len(texts), type(error).__name__)
    return []


def embed_passages(
    chunks: Sequence[tuple[str, str]],
    filename: str,
    on_progress: Callable[[int], None] | None = None,
    embed: Callable[[list[str]], list[list[float]]] | None = None,
) -> list[list[float]]:
    """Vettori di tutti i passaggi (testo, sezione) di un documento, o [].

    A gruppi, e tutto o niente: un gruppo mancante sposterebbe i vettori dei
    successivi sui passaggi sbagliati. Al primo insuccesso si smette di chiamare
    il modello; ci riprova ``core/embedding_backfill.py``.
    """
    embed = embed or embed_texts
    vectors: list[list[float]] = []
    failed = False
    for start in range(0, len(chunks), _BATCH_SIZE):
        batch = [
            format_chunk_for_embedding(text, filename, locator) for text, locator in chunks[start : start + _BATCH_SIZE]
        ]
        if not failed:
            result = embed(batch)
            failed = len(result) != len(batch)
            vectors.extend(result)
        if on_progress is not None:
            on_progress(start + len(batch))
    return [] if failed else vectors


def min_semantic_score() -> float:
    """Restituisce la soglia minima per il punteggio semantico di recupero.

    Derivata da SCORE_THRESHOLD_LOW nel config: le corrispondenze con un
    punteggio semantico al di sotto di questa soglia vengono filtrate.
    """
    return float(cfg.SCORE_THRESHOLD_LOW)
