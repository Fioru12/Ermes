"""Prova di un Ermes appena installato: accesso, PDF scansionato, risposta.

Lo esegue la CI con il Python incluso nell'installazione. Con --verifica-dati
controlla solo che la biblioteca creata prima ci sia ancora (dopo un aggiornamento).
"""

from __future__ import annotations

import argparse
import io
import re
import time
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont

NOME = "Prova installazione"
TESTO = ["Regolamento interno", "Il rimborso chilometrico", "per le trasferte", "vale 42 centesimi"]


def pdf_scansionato() -> bytes:
    """Un PDF che contiene solo un'immagine: senza OCR e' vuoto."""
    pagina = Image.new("RGB", (1240, 1754), "white")
    disegno = ImageDraw.Draw(pagina)
    carattere = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 60)
    for numero, riga in enumerate(TESTO):
        disegno.text((120, 160 + 110 * numero), riga, fill="black", font=carattere)
    uscita = io.BytesIO()
    pagina.save(uscita, "PDF", resolution=150)
    return uscita.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("cartella", type=Path, help="Dove e' installato Ermes")
    parser.add_argument("--verifica-dati", action="store_true")
    args = parser.parse_args()
    accesso = (args.cartella / "LOCAL_LOGIN.txt").read_text(encoding="utf-8")
    password = re.search(r"^Password: (.+)$", accesso, re.MULTILINE)
    assert password, "LOCAL_LOGIN.txt senza password"

    with httpx.Client(base_url="http://127.0.0.1:8502", timeout=60) as client:
        avvisi = client.get("/health").json()["warnings"]
        assert not [a for a in avvisi if "OCR" in a], avvisi
        assert '<div id="root"' in client.get("/").text, "interfaccia non servita"
        client.post(
            "/api/auth/login", json={"username": "admin", "password": password.group(1).strip()}
        ).raise_for_status()
        biblioteche = client.get("/api/libraries").raise_for_status().json()["items"]
        if args.verifica_dati:
            assert NOME in [b["name"] for b in biblioteche], "la biblioteca e' andata persa"
            print("DATI_CONSERVATI")
            return 0

        creata = client.post("/api/libraries", json={"name": NOME, "description": "", "visibility": "private"})
        indirizzo = f"/api/libraries/{creata.raise_for_status().json()['id']}"
        client.put(f"{indirizzo}/assistant-policy", json={"mode": "evidence_only"}).raise_for_status()
        client.post(
            f"{indirizzo}/documents", files={"file": ("scansione.pdf", pdf_scansionato(), "application/pdf")}
        ).raise_for_status()
        for _ in range(60):
            lavori = client.get(f"{indirizzo}/ingestion-jobs").raise_for_status().json()["items"]
            if lavori and lavori[0]["status"] in {"ready", "failed"}:
                break
            time.sleep(1)
        assert lavori[0]["status"] == "ready", lavori
        risposta = client.post(
            f"{indirizzo}/ask", json={"question": "Quanto vale il rimborso chilometrico per le trasferte?"}
        )
        esito = risposta.raise_for_status().json()
        assert esito["status"] == "answered", esito
        assert "42 centesimi" in str(esito), esito
        assert esito["citations"][0]["filename"] == "scansione.pdf", esito
    print("INSTALLAZIONE_OK: letto un PDF scansionato e risposto con la fonte")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
