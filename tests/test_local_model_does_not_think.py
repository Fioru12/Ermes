"""Chi scrive con un modello locale non deve aspettare il suo ragionamento.

Con `qwen3.5:9b`, il modello proposto dagli installatori, il ragionamento faceva
superare il tempo limite e Ermes mostrava solo gli estratti.
"""

import httpx
import pytest

from config import cfg
from core import document_summary, evidence_assistant, hyde, library_studio


@pytest.fixture
def richieste(monkeypatch):
    """Registra cio' che arriva davvero a Ollama, qualunque strada prenda."""
    viste: list[dict] = []

    def post(*args, **kwargs):
        viste.append(kwargs["json"])
        richiesta = httpx.Request("POST", "http://ollama.test/api/chat")
        return httpx.Response(200, json={"message": {"content": "Entro cinque giorni [1]."}}, request=richiesta)

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(httpx.Client, "post", lambda _client, *args, **kwargs: post(*args, **kwargs))
    return viste


@pytest.mark.parametrize(
    "chiama",
    [
        lambda: evidence_assistant._call_ollama("domanda"),
        lambda: document_summary._call_ollama_summary("documento"),
        lambda: library_studio._ollama("compito"),
        lambda: hyde.generate_hypothetical_document("Quando si chiedono le ferie estive?", mode="local_ollama"),
    ],
    ids=["risposta", "riassunto", "studio", "hyde"],
)
def test_every_local_generation_switches_reasoning_off(richieste, chiama):
    chiama()

    assert [r["model"] for r in richieste] == [cfg.DEFAULT_MODEL_ID]
    assert richieste[0]["think"] is False


def test_the_local_model_reports_the_rule_instead_of_concluding(richieste):
    """ "Posso collegare una chiavetta USB?" riceveva "Si'" dal divieto citato."""
    evidence_assistant._call_ollama("domanda")

    istruzioni = richieste[0]["messages"][0]["content"]
    assert "Non iniziare con si' o" in istruzioni
    assert "chi legge applica" in istruzioni
    assert "NON_EVIDENCE" in istruzioni
