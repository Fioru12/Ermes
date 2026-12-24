"""Quanti utenti insieme regge un'istanza di Ermes, e con che attesa.

Avvia un server vero in una cartella temporanea, carica il corpus PMI e altri
documenti, poi simula utenti distinti che cercano e fanno domande con una pausa
fra l'una e l'altra, mentre un redattore continua a caricare. Nessun modello:
misura recupero, permessi e database, non la generazione.

    python evaluation/load_test.py --users 10 25 50 --documents 200 --seconds 30

Con ERMES_DATABASE_URL usa quel PostgreSQL, che deve essere di prova.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import secrets
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def start_server(base_dir: str, port: int, password: str) -> subprocess.Popen:
    environment = {
        **os.environ,
        "ERMES_BASE_DIR": base_dir,
        "ERMES_ADMIN_USERNAME": "capo",
        "ERMES_ADMIN_PASSWORD": password,
        "ERMES_API_KEY": "",
        "ERMES_BACKUP_ENABLED": "0",
        "ERMES_LOG_LEVEL": "WARNING",
        "ERMES_LIBRARY_SEMANTIC_SEARCH": "0",
    }
    with open(Path(base_dir) / "server.log", "wb") as log:
        return subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "api:app", "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
            cwd=ROOT,
            env=environment,
            stdout=log,
            stderr=log,
        )


def prepare(admin: httpx.Client, documents: int, users: int, password: str) -> str:
    library = admin.post("/api/libraries", json={"name": "Carico", "visibility": "private"}).raise_for_status().json()
    url = f"/api/libraries/{library['id']}"
    admin.put(f"{url}/assistant-policy", json={"mode": "evidence_only"}).raise_for_status()
    noise = [item["text"] for item in json.loads((ROOT / "evaluation/noise_corpus.json").read_text(encoding="utf-8"))]
    chooser = random.Random(7)
    files = [(path.name, path.read_bytes()) for path in (ROOT / "evaluation/pmi_corpus").rglob("*.md")]
    while len(files) < documents:
        body = "\n\n".join(f"## Punto {n}\n\n{chooser.choice(noise)}" for n in range(12))
        files.append((f"documento-{len(files)}.md", body.encode()))
    for name, content in files:
        while True:
            response = admin.post(f"{url}/documents", files={"file": (name, content, "text/markdown")})
            if response.status_code != 429:
                break
            time.sleep(2)
        response.raise_for_status()
    while any(
        item["status"] not in {"ready", "failed"} for item in admin.get(f"{url}/documents").raise_for_status().json()["items"]
    ):
        time.sleep(1)
    for number in range(users):
        account = {"username": f"utente{number}", "role": "viewer", "password": password}
        admin.post("/api/accounts", json=account).raise_for_status()
        admin.put(f"{url}/members", json={"username": account["username"], "role": "viewer"}).raise_for_status()
    return url


def run(base_url: str, url: str, sessions: list[httpx.Client], admin: httpx.Client, seconds: float) -> dict:
    questions = [item["query"] for item in json.loads((ROOT / "evaluation/pmi_gold_set.json").read_text(encoding="utf-8"))]
    times: list[float] = []
    outcomes: Counter = Counter()
    lock = threading.Lock()
    stop = time.monotonic() + seconds

    def record(call) -> None:
        started = time.perf_counter()
        try:
            status = str(call().status_code)
        except httpx.HTTPError as error:
            status = type(error).__name__
        elapsed = time.perf_counter() - started
        with lock:
            times.append(elapsed)
            outcomes[status] += 1

    def person(client: httpx.Client, seed: int) -> None:
        chooser = random.Random(seed)
        time.sleep(chooser.uniform(0, 1))
        while time.monotonic() < stop:
            question = chooser.choice(questions)
            if chooser.random() < 0.5:
                record(lambda: client.get(f"{url}/search", params={"q": question}))
            else:
                record(lambda: client.post(f"{url}/ask", json={"question": question}))
            time.sleep(chooser.uniform(0.5, 1.5))

    def editor() -> None:
        number = 0
        while time.monotonic() < stop:
            number += 1
            content = f"# Nota {number}\n\nTesto caricato durante la prova {secrets.token_hex(4)}.".encode()
            files = {"file": (f"nota-{secrets.token_hex(4)}.md", content, "text/markdown")}
            record(lambda files=files: admin.post(f"{url}/documents", files=files))
            time.sleep(1)

    threads = [threading.Thread(target=person, args=(client, n)) for n, client in enumerate(sessions)]
    threads.append(threading.Thread(target=editor))
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    cuts = statistics.quantiles(times, n=100)
    errors = {status: count for status, count in outcomes.items() if not status.startswith("2")}
    return {
        "utenti": len(sessions),
        "richieste": len(times),
        "al_secondo": round(len(times) / seconds, 1),
        "p50_ms": round(cuts[49] * 1000),
        "p95_ms": round(cuts[94] * 1000),
        "p99_ms": round(cuts[98] * 1000),
        "errori": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--users", type=int, nargs="+", default=[10, 25, 50])
    parser.add_argument("--documents", type=int, default=200)
    parser.add_argument("--seconds", type=float, default=30)
    options = parser.parse_args()
    password = secrets.token_urlsafe(16) + "aA1!"
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"
    failed = False
    with tempfile.TemporaryDirectory(prefix="ermes_carico_", ignore_cleanup_errors=True) as base_dir:
        server = start_server(base_dir, port, password)
        try:
            for _ in range(60):
                try:
                    httpx.get(f"{base_url}/health", timeout=5)
                    break
                except httpx.HTTPError:
                    time.sleep(1)

            def login(username: str) -> httpx.Client:
                client = httpx.Client(base_url=base_url, timeout=60)
                client.post("/api/auth/login", json={"username": username, "password": password}).raise_for_status()
                return client

            admin = login("capo")
            url = prepare(admin, options.documents, max(options.users), password)
            sessions = [login(f"utente{number}") for number in range(max(options.users))]
            for users in options.users:
                result = run(base_url, url, sessions[:users], admin, options.seconds)
                failed |= bool(result["errori"])
                print(json.dumps(result, ensure_ascii=False), flush=True)
        except Exception:
            print((Path(base_dir) / "server.log").read_text(encoding="utf-8", errors="replace")[-3000:], file=sys.stderr)
            raise
        finally:
            server.terminate()
            server.wait(timeout=20)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
