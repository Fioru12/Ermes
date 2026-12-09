"""Un documento riservato non deve uscire da NESSUNA strada.

Il 9 dicembre 2026 un lettore escluso da un foglio di calcolo ne riceveva il
contenuto facendo una domanda o con una query SQL, mentre elenco, ricerca e
download lo nascondevano correttamente: i test controllavano le strade note.
Qui si provano tutte, comprese quelle GET che verranno aggiunte in futuro.
"""

import pytest
from fastapi.testclient import TestClient

from api import app
from api.auth import _verify_api_key
from api.libraries import _answer_question, get_library_store
from core.library_store import LibraryStore
from core.storage_provider import get_storage_provider

SECRET = "91234"
FILENAME = "stipendi-riservati.csv"
CSV = f"nome,stipendio\nAnna Prova,{SECRET}\n".encode()
MARIO = {"username": "mario", "role": "viewer"}
EDITOR = {"username": "mario", "role": "editor"}
QUESTION = "Quanto e' lo stipendio totale? Elenca Anna Prova"


@pytest.fixture
def biblioteca(tmp_path):
    store = LibraryStore(tmp_path / "acl.sqlite3")
    library = store.create_library("HR", owner_id="capo")
    store.set_library_member(library["id"], "mario", "editor")
    path = f"{library['id']}/{FILENAME}"
    get_storage_provider().save(path, CSV)
    document = store.add_document(
        library["id"], FILENAME, "text/csv", CSV, path, chunks=[f"nome stipendio Anna Prova {SECRET}"]
    )
    job = store.start_ingestion_job(library["id"], FILENAME, document["id"])
    failed = store.start_ingestion_job(library["id"], FILENAME, document["id"])
    with store._connection() as connection:
        connection.execute("UPDATE ingestion_jobs SET status = 'dead_letter' WHERE id = ?", (failed["id"],))
    store.set_document_acl(library["id"], document["id"], ["capo"])
    return store, library["id"], document["id"], job["id"]


@pytest.fixture
def client_for(biblioteca):
    def build(actor):
        app.dependency_overrides[_verify_api_key] = lambda: actor
        app.dependency_overrides[get_library_store] = lambda: biblioteca[0]
        return TestClient(app, raise_server_exceptions=False)

    yield build
    app.dependency_overrides.pop(_verify_api_key, None)
    app.dependency_overrides.pop(get_library_store, None)


def _leaks(response) -> bool:
    return SECRET in response.text or FILENAME in response.text


def _get_routes():
    """Tutte le GET dell'applicazione che parlano di biblioteche, comprese le future."""
    for path, operations in app.openapi()["paths"].items():
        if "get" in operations and "{library_id}" in path:
            yield path


@pytest.mark.parametrize("actor", [MARIO, EDITOR], ids=["lettore", "redattore"])
def test_no_get_route_shows_a_restricted_document(biblioteca, client_for, actor):
    _, library_id, document_id, job_id = biblioteca
    client = client_for(actor)
    values = {"library_id": library_id, "document_id": document_id, "job_id": job_id}
    leaking = []
    tried = 0
    for template in _get_routes():
        path = template
        for name, value in values.items():
            path = path.replace("{" + name + "}", value)
        if "{" in path:
            continue
        tried += 1
        if _leaks(client.get(path, params={"q": "stipendio Anna", "from": 1, "to": 1})):
            leaking.append(template)
    assert tried >= 10
    assert not leaking, " | ".join(leaking)


@pytest.mark.parametrize(
    "path,body",
    [
        ("/api/libraries/{library}/ask", {"question": QUESTION}),
        ("/api/libraries/{library}/ask/stream", {"question": QUESTION}),
        ("/api/libraries/federated/search", {"query": "stipendio Anna"}),
        ("/api/libraries/federated/ask/stream", {"question": QUESTION}),
        ("/api/libraries/{library}/documents/{document}/query-table", {"query": "SELECT * FROM data"}),
        ("/api/libraries/{library}/studio/questions", {}),
        ("/api/integrations/automation/ask", {"library_id": "{library}", "question": QUESTION}),
    ],
)
def test_no_post_route_shows_a_restricted_document(biblioteca, client_for, path, body):
    _, library_id, document_id, _ = biblioteca
    path = path.format(library=library_id, document=document_id)
    body = {k: (v.format(library=library_id) if k == "library_id" else v) for k, v in body.items()}
    response = client_for(MARIO).post(path, json=body)
    # Un indirizzo sbagliato non deve far passare il test a vuoto.
    expected = 404 if path.endswith("query-table") else 200
    assert response.status_code == expected, (path, response.status_code, response.text[:200])
    # La domanda stessa nomina "Anna Prova": conta il dato riservato, non l'eco.
    assert SECRET not in response.text, response.text[:300]
    assert FILENAME not in response.text, response.text[:300]


def test_someone_allowed_still_gets_the_table(biblioteca, client_for):
    _, library_id, document_id, _ = biblioteca
    client = client_for({"username": "capo", "role": "editor"})
    rows = client.post(f"/api/libraries/{library_id}/documents/{document_id}/query-table", json={"query": "SELECT * FROM data"})
    assert SECRET in rows.text
    assert SECRET in client.post(f"/api/libraries/{library_id}/ask", json={"question": QUESTION}).text
    assert FILENAME in client.get(f"/api/libraries/{library_id}/ingestion-jobs").text


def test_a_chat_channel_never_gets_restricted_documents_even_if_the_owner_linked_it(biblioteca):
    """In un canale non si sa chi legge. La cache non deve passare i risultati
    del proprietario al canale, ne' viceversa."""
    import asyncio

    from api.chat_webhooks import _resolve_answer_text

    store, library_id, _, _ = biblioteca
    capo = {"username": "capo", "role": "editor"}
    store.add_chat_integration(library_id, "slack", "C-prova", created_by="capo")
    assert SECRET in str(_answer_question(store, library_id, QUESTION, 3, capo))

    reply = asyncio.run(_resolve_answer_text(store, "slack", "C-prova", QUESTION))

    assert SECRET not in reply and FILENAME not in reply
    assert SECRET in str(_answer_question(store, library_id, QUESTION, 3, capo))


def test_an_editor_cannot_requeue_a_job_of_another_library(biblioteca, client_for):
    store, library_id, document_id, _ = biblioteca
    other = store.create_library("Altra", owner_id="mario")
    job = store.list_dead_letter_jobs(library_id)[0]

    response = client_for(EDITOR).post(f"/api/libraries/{other['id']}/dead-letter-jobs/{job['id']}/reprocess")

    assert response.status_code == 404
    assert store.get_ingestion_job(job["id"])["status"] == "dead_letter"
