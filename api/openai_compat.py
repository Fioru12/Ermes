"""
api/openai_compat.py
Ermes dentro gli strumenti che parlano "come OpenAI" (voce C-31 del catalogo).

Ogni biblioteca che la chiave puo' leggere appare come un modello. Una domanda
passa da `_answer_question`, la stessa funzione della pagina web, di MCP e di
Slack: stessi permessi, stessa verifica, stesso registro, stesso "non lo so".
Qui si traducono solo richiesta e risposta.
"""

from __future__ import annotations

import json
import time
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from api.auth import _verify_api_key, rate_limited
from api.libraries import _answer_question, get_library_store
from core.library_store import LibraryStore

router = APIRouter(prefix="/api/openai/v1", tags=["Compatibilita' OpenAI"])

# Gli stessi limiti di AskLibraryRequest.
_MIN_DOMANDA, _MAX_DOMANDA, _MAX_TURNI, _TOP_K = 2, 2000, 3, 3


class ChatMessage(BaseModel):
    role: str = Field(max_length=20)
    content: str | list[dict[str, Any]] | None = None


class ChatCompletionRequest(BaseModel):
    """I campi non elencati (temperature, max_tokens, tools...) si ignorano: i
    client li mandano sempre, e la risposta viene dai documenti."""

    model: str = Field(min_length=1, max_length=100)
    messages: list[ChatMessage] = Field(min_length=1, max_length=1000)
    stream: bool = False
    n: int | None = None


def _errore(status: int, messaggio: str, codice: str) -> JSONResponse:
    corpo = {"error": {"message": messaggio, "type": "invalid_request_error", "param": None, "code": codice}}
    return JSONResponse(corpo, status_code=status)


def _testo(messaggio: ChatMessage) -> str:
    """Il testo del messaggio. ValueError se contiene altro, per esempio un'immagine:
    rispondere ignorandola farebbe credere che sia stata letta."""
    if isinstance(messaggio.content, list):
        if any(parte.get("type") != "text" for parte in messaggio.content):
            raise ValueError("Ermes accetta solo testo")
        return "\n".join(str(parte.get("text") or "") for parte in messaggio.content).strip()
    return (messaggio.content or "").strip()


def _con_fonti(risposta: dict[str, Any]) -> str:
    """Risposta, avvisi e fonti in un testo solo: questi strumenti mostrano solo il testo."""
    parti = [str(risposta["answer"])]
    parti += [f"Attenzione: {avviso['text']}" for avviso in risposta["meta"]["notices"]]
    fonti = [f"[{c['marker']}] {c['filename']} — {c['locator']}" for c in risposta["citations"]]
    if fonti:
        parti.append("Fonti:\n" + "\n".join(fonti))
    return "\n\n".join(parti)


@router.get("/models", summary="Le biblioteche leggibili, come modelli")
def list_models(
    user: dict = Depends(_verify_api_key),
    store: LibraryStore = Depends(get_library_store),
) -> dict[str, Any]:
    return {
        "object": "list",
        "data": [
            {"id": b["id"], "object": "model", "created": 0, "owned_by": "ermes", "name": b["name"]}
            for b in store.list_libraries(user)
        ],
    }


@router.post(
    "/chat/completions",
    summary="Domanda a una biblioteca nel formato di OpenAI",
    dependencies=[Depends(rate_limited)],
)
def chat_completions(
    request: ChatCompletionRequest,
    user: dict = Depends(_verify_api_key),
    store: LibraryStore = Depends(get_library_store),
) -> Any:
    if request.n not in (None, 1):
        return _errore(400, "Ermes da' una sola risposta per domanda (n = 1)", "unsupported_parameter")
    # Le istruzioni di sistema non entrano: non possono cambiare le regole con
    # cui Ermes risponde. Delle risposte precedenti non si usa niente, come
    # nella pagina web (core/question_rewriter.py spiega perche').
    utente = [m for m in request.messages if m.role == "user"]
    if not utente or request.messages[-1].role != "user":
        return _errore(400, "L'ultimo messaggio deve essere la domanda dell'utente", "invalid_messages")
    try:
        domanda = _testo(utente[-1])
    except ValueError as errore:
        return _errore(400, str(errore), "unsupported_content")
    if not _MIN_DOMANDA <= len(domanda) <= _MAX_DOMANDA:
        return _errore(400, f"La domanda deve avere da {_MIN_DOMANDA} a {_MAX_DOMANDA} caratteri", "invalid_length")

    precedenti = []
    for messaggio in utente[:-1][-_MAX_TURNI:]:
        try:
            testo = _testo(messaggio)
        except ValueError:
            continue
        if 1 <= len(testo) <= _MAX_DOMANDA:
            precedenti.append({"question": testo})

    try:
        risposta = _answer_question(store, request.model, domanda, _TOP_K, user, history=precedenti)
    except HTTPException as errore:
        if errore.status_code != 404:
            raise
        # Inesistente e vietata danno la stessa risposta, come altrove.
        return _errore(404, "Biblioteca non trovata", "model_not_found")

    testo = _con_fonti(risposta)
    base = {"id": f"chatcmpl-{uuid.uuid4().hex}", "created": int(time.time()), "model": request.model}
    if request.stream:
        # La risposta e' gia' pronta e controllata: si manda intera, non a pezzi
        # che poi la verifica potrebbe smentire.
        def eventi():
            for delta, fine in (({"role": "assistant", "content": testo}, None), ({}, "stop")):
                scelta = {"index": 0, "delta": delta, "finish_reason": fine}
                pezzo = base | {"object": "chat.completion.chunk", "choices": [scelta]}
                yield f"data: {json.dumps(pezzo, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(
            eventi(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        )
    return base | {
        "object": "chat.completion",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": testo}, "finish_reason": "stop"}],
        # Ermes non conta i token: zero, invece di un numero inventato.
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        "ermes": {
            "status": risposta["status"],
            "citations": risposta["citations"],
            "notices": risposta["meta"]["notices"],
        },
    }
