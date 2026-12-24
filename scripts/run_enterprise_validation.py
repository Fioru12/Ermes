"""Prova il profilo aziendale acceso davvero: PostgreSQL, S3, cifratura, worker.

Va lanciato dopo scripts/run_demo_validation.py, che carica i documenti, contro
lo stesso `docker compose --profile enterprise`. Controlla quello che dai soli
file di configurazione non si vede: che i dati siano finiti nel database e nel
bucket configurati, cifrati, e che tornino da un backup.

ATTENZIONE: cancella la biblioteca demo e ripristina un backup. Solo su
un'istanza di prova: chiede --istanza-di-prova.
"""

from __future__ import annotations

import os
import secrets
import subprocess
import sys
import time

import httpx
from run_demo_validation import BASE_URL, EXPECTED_ANSWERS, LIBRARY_NAME, authenticate, configure_environment

SECOND = "ermes-app-prova-2"


def compose(*arguments: str) -> str:
    done = subprocess.run(["docker", "compose", *arguments], capture_output=True, text=True, timeout=180)
    if done.returncode != 0:
        raise RuntimeError(f"docker compose {' '.join(arguments[:4])}: {done.stderr.strip()}")
    return done.stdout.strip()


def sql(query: str) -> str:
    return compose("exec", "-T", "postgres", "psql", "-U", "ermes", "-d", "ermes", "-tAc", query)


def in_app(code: str) -> str:
    return compose("exec", "-T", "app", "python", "-c", code)


def check(condition: bool, message: str) -> None:
    print(("OK   " if condition else "FAIL ") + message, flush=True)
    if not condition:
        raise RuntimeError(message)


def demo_library(client: httpx.Client) -> dict | None:
    items = client.get("/api/libraries").raise_for_status().json()["items"]
    return next((item for item in items if item["name"] == LIBRARY_NAME), None)


def answers(client: httpx.Client, library_id: str) -> bool:
    question, source = EXPECTED_ANSWERS[0]
    response = client.post(f"/api/libraries/{library_id}/ask", json={"question": question})
    return response.is_success and source in response.text


def check_every_get_route(client: httpx.Client, library_id: str) -> None:
    """Le query scritte per SQLite che PostgreSQL rifiuta si vedono solo cosi'."""
    document = client.get(f"/api/libraries/{library_id}/documents").raise_for_status().json()["items"][0]
    values = {"library_id": library_id, "document_id": document["id"]}
    broken, tried = [], 0
    for template, operations in client.get("/openapi.json").raise_for_status().json()["paths"].items():
        path = template
        for name, value in values.items():
            path = path.replace("{" + name + "}", value)
        if "get" not in operations or "{" in path or "stream" in path:
            continue
        tried += 1
        status = client.get(path, params={"q": "annual leave", "from": 1, "to": 1}).status_code
        if status >= 500:
            broken.append(f"{template} -> {status}")
    check(tried > 20 and not broken, f"{tried} pagine GET senza errori del server {broken or ''}")


def check_second_instance(client: httpx.Client, library_id: str, document_id: str) -> None:
    """Due istanze sullo stesso database: cio' che si toglie su una sparisce subito sull'altra."""
    # La porta alternativa resta sul solo computer locale.
    compose("--profile", "enterprise", "run", "-d", "--no-deps", "--name", SECOND, "-p", "127.0.0.1:8503:8502", "app")
    try:
        with httpx.Client(base_url="http://127.0.0.1:8503", timeout=60.0, cookies=client.cookies) as second:
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                try:
                    if second.get("/health").is_success:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(2)
            check(demo_library(second) is not None, "la seconda istanza riconosce la sessione aperta sulla prima")

            password = secrets.token_urlsafe(16) + "aA1!"
            account = {"username": "prova-escluso", "role": "viewer", "password": password}
            client.post("/api/accounts", json=account).raise_for_status()
            member = {"username": account["username"], "role": "viewer"}
            client.put(f"/api/libraries/{library_id}/members", json=member).raise_for_status()
            with httpx.Client(base_url="http://127.0.0.1:8503", timeout=60.0) as reader:
                login = {"username": account["username"], "password": password}
                reader.post("/api/auth/login", json=login).raise_for_status()
                url = f"/api/libraries/{library_id}/documents/{document_id}/download"
                before = reader.get(url).status_code
                acl = f"/api/libraries/{library_id}/documents/{document_id}/acl"
                client.put(
                    acl, json={"usernames": [os.environ.get("ERMES_ADMIN_USERNAME", "admin")]}
                ).raise_for_status()
                after = reader.get(url).status_code
                check(
                    (before, after) == (200, 404),
                    f"permesso tolto sulla prima, negato sulla seconda ({before}, {after})",
                )
                client.put(acl, json={"usernames": []}).raise_for_status()
    finally:
        subprocess.run(["docker", "rm", "-f", SECOND], capture_output=True, timeout=60)


def main() -> int:
    if "--istanza-di-prova" not in sys.argv:
        print(__doc__)
        return 2
    configure_environment()
    with httpx.Client(base_url=BASE_URL, timeout=60.0) as client:
        authenticate(client)
        library = demo_library(client)
        if library is None:
            raise RuntimeError("Biblioteca demo assente: lanciare prima scripts/run_demo_validation.py")

        rows = int(sql("SELECT COUNT(*) FROM documents"))
        check(rows > 0, f"{rows} documenti in PostgreSQL")
        local = in_app("import pathlib; print(pathlib.Path('/app/data/ermes_knowledge.sqlite3').exists())")
        check(local == "False", "nessun database SQLite locale")

        raw = in_app(
            "from core.storage_provider import get_storage_provider as g\n"
            "from core.library_store import open_library_store\nfrom config import cfg\n"
            "s = open_library_store(cfg); p = g(encrypted=False)\n"
            "docs = [d for l in s.list_libraries() for d in s.list_documents(l['id'])]\n"
            "print(type(p).__name__, len(docs), all(p.get(d['storage_path']).startswith(b'ERM1') for d in docs))"
        )
        check(raw == f"S3StorageProvider {rows} True", f"originali nel bucket e cifrati ({raw})")
        document = client.get(f"/api/libraries/{library['id']}/documents").json()["items"][0]
        original = client.get(f"/api/libraries/{library['id']}/documents/{document['id']}/download")
        check(original.is_success and not original.content.startswith(b"ERM1"), "scaricati in chiaro da chi puo'")
        check_every_get_route(client, library["id"])

        # Il worker prende un lavoro da solo, senza passare dall'app.
        sql(
            "INSERT INTO ingestion_jobs (id, library_id, document_id, filename, status, created_at) "
            "SELECT 'prova-worker', library_id, id, filename, 'queued', created_at FROM documents ORDER BY id LIMIT 1"
        )
        for _ in range(30):
            status = sql("SELECT status FROM ingestion_jobs WHERE id = 'prova-worker'")
            if status not in {"queued", "processing"}:
                break
            time.sleep(1)
        check(status == "ready", f"il worker indicizza da solo (stato: {status})")

        check_second_instance(client, library["id"], document["id"])

        compose("restart", "postgres")
        deadline = time.monotonic() + 60
        while not (recovered := answers(client, library["id"])) and time.monotonic() < deadline:
            time.sleep(2)
        check(recovered, "l'app si ricollega dopo il riavvio di PostgreSQL")

        backup = client.post("/backup/create").raise_for_status().json()["data"]
        check("postgres_db" in backup["items"], "il backup contiene PostgreSQL")
        check(any("S3" in warning for warning in backup["warnings"]), "il backup avvisa che gli originali sono su S3")
        client.delete(f"/api/libraries/{library['id']}").raise_for_status()
        check(demo_library(client) is None, "biblioteca cancellata")
        leftovers = in_app(
            "from core.storage_provider import get_storage_provider as g\n"
            f"p = g(encrypted=False); print(p._get_client().list_objects_v2(Bucket=p.bucket_name, Prefix='{library['id']}/').get('KeyCount'))"
        )
        check(leftovers == "0", "cancellati anche gli originali nel bucket")
        client.post(f"/backup/restore/{backup['name']}").raise_for_status()
        restored = demo_library(client)
        check(restored is not None and restored["id"] == library["id"], "biblioteca tornata dal backup")
        check(answers(client, library["id"]), "risponde di nuovo, con la fonte")
    print("Profilo aziendale verificato.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
