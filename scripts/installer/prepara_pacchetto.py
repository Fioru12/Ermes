"""Prepara la cartella che `ermes_setup.iss` trasforma in Ermes-Setup.exe.

Mette insieme il codice dell'applicazione, Python 3.14 con le librerie gia'
installate, l'interfaccia compilata e Tesseract con italiano e inglese. Chi
installa non deve avere nulla.

Dal repository si copiano solo i file tracciati da Git: `.env`, `data/`, log e
ambienti virtuali restano fuori anche se sono nella cartella. Un controllo
finale ferma la build se ne trova comunque uno.

Si esegue su Windows con Python 3.14, dopo `npm run build` e
`scripts/build_exe.ps1`:

    python scripts/installer/prepara_pacchetto.py --tesseract <cartella vcpkg installata>
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import io
import json
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

RADICE = Path(__file__).resolve().parents[2]
DESTINAZIONE = RADICE / "build" / "installer"

# Cartelle e file del repository che servono all'applicazione installata.
SORGENTI = (
    "api",
    "core",
    "config",
    "scripts/provision_local_demo_auth.py",
    "scripts/configure_ai.py",
    "scripts/rete_ufficio.py",
    ".env.example",
    "requirements.txt",
    "pyproject.toml",
    "Ermes.ico",
    "LICENSE",
    "NOTICE",
    "THIRD_PARTY_NOTICES.md",
)

# Non la 3.11 usata altrove: per Windows si ferma alla 3.11.9 (aprile 2024), senza
# le correzioni di sicurezza successive. Va aggiornata a ogni rilascio di Ermes:
# `avvisi_python` segnala nella build quando e' rimasta indietro.
PYTHON_VERSIONE = "3.14.11"
PYTHON_URL = f"https://www.python.org/ftp/python/{PYTHON_VERSIONE}/python-{PYTHON_VERSIONE}-embed-amd64.zip"
PYTHON_SHA256 = (
    "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"  # pubblicato nella pagina del rilascio
)

TESSDATA_URL = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/"
# Identificativi Git dei file in quella versione: cambiano se cambia un byte.
TESSDATA = {
    "ita.traineddata": "edbffbe0e51892b240630b5eeabededa7e7c9c4f",
    "eng.traineddata": "bbef4675053b5b468cdb477053e28b1c698ba08e",
    "LICENSE": "d645695673349e3947e8e5ae42332d0ac3164cd7",
}

NOMI_VIETATI = {".env", ".env.monitoring", "local_login.txt", ".venv-ermes", ".git"}
CARTELLE_VIETATE = {
    "data",
    "storage",
    "security",
    "logs",
    "backups",
    "documenti",
    "chroma_db",
    "per-i-colleghi",
}  # solo in radice
SUFFISSI_VIETATI = (".sqlite3", ".sqlite", ".db", ".pem", ".key", ".log")
# Certificati pubblici delle autorita', distribuiti dentro le librerie Python.
PEM_PUBBLICI = {"cacert.pem"}


def percorsi_vietati(cartella: Path) -> list[str]:
    """I file che non devono mai finire nell'installer."""
    trovati = []
    for percorso in sorted(cartella.rglob("*")):
        relativo = percorso.relative_to(cartella)
        nome = percorso.name.lower()
        if (
            any(parte.lower() in NOMI_VIETATI for parte in relativo.parts)
            or relativo.parts[0].lower() in CARTELLE_VIETATE
            or (percorso.is_file() and nome.endswith(SUFFISSI_VIETATI) and nome not in PEM_PUBBLICI)
        ):
            trovati.append(relativo.as_posix())
    return trovati


def file_tracciati() -> list[str]:
    esito = subprocess.run(
        ["git", "ls-files", "-z", "--", *SORGENTI],
        cwd=RADICE,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return [f for f in esito.stdout.split("\0") if f]


def requisiti_del_pacchetto(testo: str) -> str:
    """requirements.txt senza pytest, che serve a chi sviluppa, e senza psycopg.

    psycopg e' LGPL e serve solo con PostgreSQL: su un singolo PC Ermes usa SQLite.
    """
    return "\n".join(riga for riga in testo.splitlines() if not re.match(r"(pytest|psycopg)\b", riga.strip()))


def licenza_vietata(espressione: str) -> bool:
    return bool(re.search(r"GPL", espressione, re.IGNORECASE))


def licenza_dichiarata(pacchetto: importlib.metadata.Distribution) -> str:
    dati = pacchetto.metadata
    categorie = [c for c in dati.get_all("Classifier") or [] if c.startswith("License")]
    # Il campo License a volte contiene il testo intero: il nome sta all'inizio.
    testi = [*(dati.get_all("License-Expression") or []), *(dati.get_all("License") or [])]
    return " ".join([t[:200] for t in testi] + categorie)


def _scarica(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as risposta:  # nosec B310 - indirizzi costanti https
        contenuto: bytes = risposta.read()
    return contenuto


def _git_blob(contenuto: bytes) -> str:
    # E' il formato di Git, non una scelta di sicurezza.
    return hashlib.sha1(b"blob %d\0" % len(contenuto) + contenuto, usedforsecurity=False).hexdigest()


def copia_applicazione(destinazione: Path) -> None:
    for relativo in file_tracciati():
        arrivo = destinazione / relativo
        arrivo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(RADICE / relativo, arrivo)
    dist = RADICE / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        raise SystemExit("Manca frontend/dist: esegui prima 'npm run build' in frontend.")
    shutil.copytree(dist, destinazione / "frontend" / "dist")
    if not (RADICE / "Ermes.exe").is_file():
        raise SystemExit("Manca Ermes.exe: esegui prima scripts/build_exe.ps1.")
    shutil.copyfile(RADICE / "Ermes.exe", destinazione / "Ermes.exe")


def avvisi_python(risposta: dict[str, Any]) -> list[str]:
    """Le vulnerabilita' alte o critiche in una risposta di api.osv.dev."""
    return sorted(
        v["id"]
        for v in risposta.get("vulns", [])
        if str((v.get("database_specific") or {}).get("severity", "")).lower() in {"high", "critical"}
    )


def segnala_avvisi_python() -> None:
    """Avvisa, senza fermare la build: una CVE di stanotte non e' un errore di questo codice."""
    domanda = {"package": {"name": "python", "ecosystem": "Bitnami"}, "version": PYTHON_VERSIONE}
    try:
        richiesta = urllib.request.Request("https://api.osv.dev/v1/query", data=json.dumps(domanda).encode())
        with urllib.request.urlopen(richiesta, timeout=30) as risposta:  # nosec B310 - indirizzo costante https
            gravi = avvisi_python(json.load(risposta))
    except (OSError, ValueError) as errore:
        print(f"::warning::Vulnerabilita' di Python {PYTHON_VERSIONE} non controllate: {errore}")
        return
    if gravi:
        print(f"::warning::Python {PYTHON_VERSIONE} ha {len(gravi)} vulnerabilita' gravi: {', '.join(gravi)}")
    else:
        print(f"Python {PYTHON_VERSIONE}: nessuna vulnerabilita' grave nota")


def prepara_python(cartella: Path) -> None:
    if sys.platform != "win32" or sys.version_info[:2] != (3, 14):
        raise SystemExit("Serve Python 3.14 su Windows: le librerie si installano per quella versione.")
    archivio = _scarica(PYTHON_URL)
    if hashlib.sha256(archivio).hexdigest() != PYTHON_SHA256:
        raise SystemExit("Il Python scaricato non corrisponde a quello pubblicato da python.org.")
    with zipfile.ZipFile(io.BytesIO(archivio)) as contenuto:
        contenuto.extractall(cartella)
    # La versione "embeddable" ignora la cartella corrente: ".." e' Ermes.
    (cartella / "python314._pth").write_text("python314.zip\n.\n..\nimport site\n", encoding="ascii")

    librerie = cartella / "Lib" / "site-packages"
    requisiti = DESTINAZIONE.parent / "requisiti-installer.txt"
    requisiti.write_text(
        requisiti_del_pacchetto((RADICE / "requirements.txt").read_text(encoding="utf-8")), encoding="utf-8"
    )
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--no-compile", "--disable-pip-version-check"]
        + ["--target", str(librerie), "-r", str(requisiti)],
        check=True,
    )
    copyleft = [
        f"{d.metadata['Name']} {d.version}"
        for d in importlib.metadata.distributions(path=[str(librerie)])
        if licenza_vietata(licenza_dichiarata(d))
    ]
    if copyleft:
        raise SystemExit("Librerie GPL/LGPL da togliere o valutare: " + ", ".join(copyleft))
    shutil.rmtree(librerie / "bin", ignore_errors=True)
    for prove in list(librerie.glob("*/tests")):
        shutil.rmtree(prove)


def aggiungi_librerie_microsoft(cartella: Path) -> None:
    """Copia accanto a python.exe le DLL del runtime C++ richieste e non incluse.

    Su un Windows appena installato possono mancare; sul PC di chi compila ci
    sono sempre, quindi l'errore si vedrebbe solo da chi installa.
    """
    richieste: set[str] = set()
    for binario in [*cartella.rglob("*.pyd"), *cartella.rglob("*.dll"), *cartella.rglob("*.exe")]:
        trovate = re.findall(rb"(?i)\b(?:msvcp140|vcomp140|vcruntime140)(?:_\d)?\.dll\b", binario.read_bytes())
        richieste |= {nome.decode("ascii").lower() for nome in trovate}
    for nome in sorted(richieste):
        if (cartella / nome).is_file():
            continue
        fonti = sorted(
            Path(r"C:\Program Files\Microsoft Visual Studio").glob(f"*/*/VC/Redist/MSVC/*/x64/Microsoft.VC*/{nome}")
        )
        if not fonti:
            raise SystemExit(f"{nome}: serve ma non si trova nei componenti ridistribuibili di Visual Studio.")
        shutil.copyfile(fonti[-1], cartella / nome)
        print(f"runtime Microsoft: aggiunto {nome}")


def prepara_tesseract(vcpkg: Path, cartella: Path) -> None:
    """Tesseract compilato con vcpkg (triplet x64-windows-static), i dati e le licenze."""
    cartella.mkdir(parents=True)
    shutil.copyfile(vcpkg / "tools" / "tesseract" / "tesseract.exe", cartella / "tesseract.exe")
    licenze = cartella / "licenze"
    licenze.mkdir()
    for porta in sorted((vcpkg / "share").iterdir()):
        copyright_ = porta / "copyright"
        # vcpkg-cmake e simili sono strumenti di compilazione, non finiscono nel programma.
        if not copyright_.is_file() or porta.name.startswith("vcpkg-"):
            continue
        testo = copyright_.read_text(encoding="utf-8", errors="replace")
        if licenza_vietata(testo):
            raise SystemExit(f"{porta.name}: la licenza cita la GPL, va controllata prima di distribuirlo.")
        shutil.copyfile(copyright_, licenze / f"{porta.name}.txt")
        print(f"tesseract: include {porta.name}")
    dati = cartella / "tessdata"
    dati.mkdir()
    for nome, atteso in TESSDATA.items():
        contenuto = _scarica(TESSDATA_URL + nome)
        if _git_blob(contenuto) != atteso:
            raise SystemExit(f"{nome}: contenuto diverso da quello atteso.")
        (dati / nome).write_bytes(contenuto)


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepara il contenuto di Ermes-Setup.exe.")
    parser.add_argument("--tesseract", type=Path, required=True, help="vcpkg_installed/x64-windows-static")
    args = parser.parse_args()

    shutil.rmtree(DESTINAZIONE, ignore_errors=True)
    DESTINAZIONE.mkdir(parents=True)
    segnala_avvisi_python()
    copia_applicazione(DESTINAZIONE)
    prepara_python(DESTINAZIONE / "python")
    aggiungi_librerie_microsoft(DESTINAZIONE / "python")
    prepara_tesseract(args.tesseract, DESTINAZIONE / "tesseract")

    # Il primo avvio non deve compilare migliaia di file.
    subprocess.run(
        [str(DESTINAZIONE / "python" / "python.exe"), "-m", "compileall", "-q", "--invalidation-mode", "unchecked-hash"]
        + [str(DESTINAZIONE / nome) for nome in ("api", "core", "config", "python/Lib/site-packages")],
        check=False,
    )
    vietati = percorsi_vietati(DESTINAZIONE)
    if vietati:
        raise SystemExit("File che non devono essere distribuiti: " + ", ".join(vietati[:20]))
    peso = sum(f.stat().st_size for f in DESTINAZIONE.rglob("*") if f.is_file()) / 1e6
    print(f"Pacchetto pronto in {DESTINAZIONE} ({peso:.0f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
