"""Optional local embeddings for the library retrieval path.

The module deliberately supports only the configured Ollama endpoint. Failure
is normal in a lightweight install and callers must retain keyword retrieval.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from pathlib import Path

from config import cfg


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
            timeout=10,
        )
        response.raise_for_status()
        embeddings: list[list[float]] = response.json().get("embeddings", [])
        if len(embeddings) == len(texts) and all(isinstance(item, list) for item in embeddings):
            return embeddings
    except (httpx.HTTPError, ValueError, TypeError):
        pass
    return []


def min_semantic_score() -> float:
    """Restituisce la soglia minima per il punteggio semantico di recupero.

    Derivata da SCORE_THRESHOLD_LOW nel config: le corrispondenze con un
    punteggio semantico al di sotto di questa soglia vengono filtrate.
    """
    return float(cfg.SCORE_THRESHOLD_LOW)
