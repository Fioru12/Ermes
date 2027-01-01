"""Ermes anche dagli altri PC dell'ufficio (Windows), senza un server con Docker.

Spento finche' qualcuno non lo attiva. Sul PC dove e' installato non cambia
niente: resta http://127.0.0.1:8502. Accanto si apre un secondo ingresso, solo
cifrato (https, porta 8543), e Windows Firewall lo lascia raggiungere soltanto
dalla rete locale.

Il certificato e' di questo PC e vale solo per i suoi nomi: non e' un'autorita',
quindi chi lo installa non si fida di nient'altro. La chiave privata non esce da
`security/rete`. Ai colleghi va la sola cartella `per-i-colleghi`.

    python scripts/rete_ufficio.py              # domande a console (menu Start)
    python scripts/rete_ufficio.py --attiva
    python scripts/rete_ufficio.py --disattiva
    python scripts/rete_ufficio.py --avvia      # lo usa Ermes.exe
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # il Python incluso nell'installer non aggiunge la cartella corrente

PORTA_LOCALE = 8502
PORTA_RETE = 8543
REGOLA = "Ermes - rete ufficio"
# Il massimo che anche i dispositivi Apple accettano.
DURATA_GIORNI = 825
RINNOVA_SOTTO_GIORNI = 30


class ReteNonAttivabileError(RuntimeError):
    """Manca una condizione per aprire Ermes alla rete."""


def cartella_rete(radice: Path) -> Path:
    return radice / "security" / "rete"


def cartella_colleghi(radice: Path) -> Path:
    return radice / "per-i-colleghi"


def file_attivo(radice: Path) -> Path:
    """Ermes.exe guarda se questo file esiste: il percorso e' scritto anche li'."""
    return cartella_rete(radice) / "attiva.json"


def nome_pc() -> str:
    nome = socket.gethostname()
    # Finisce in un certificato, in un indirizzo e in un file .bat.
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", nome):
        raise ReteNonAttivabileError(
            f"Il nome di questo computer ({nome}) non si puo' usare in un indirizzo web: "
            "servono solo lettere senza accento, numeri e trattini."
        )
    return nome.lower()


def indirizzo_ip() -> str | None:
    """L'indirizzo con cui questo PC esce sulla rete. Non invia niente."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as presa:
        try:
            presa.connect(("192.0.2.1", 9))
            ip = presa.getsockname()[0]
        except OSError:
            return None
    return None if ipaddress.ip_address(ip).is_loopback else ip


def problema_password(password: str) -> str | None:
    """Le stesse regole di config/validation.py, che qui bloccano sempre."""
    from config.validation import _LUNGHEZZA_PASSWORD_CONSIGLIATA, _PASSWORD_DEBOLI, _is_placeholder

    if not password:
        return "Manca la password dell'amministratore (ERMES_ADMIN_PASSWORD nel file .env)."
    if _is_placeholder(password) or password.strip().lower() in _PASSWORD_DEBOLI:
        return "La password dell'amministratore e' fra le prime che si provano: cambiala prima."
    if len(password.strip()) < _LUNGHEZZA_PASSWORD_CONSIGLIATA:
        return f"La password dell'amministratore deve avere almeno {_LUNGHEZZA_PASSWORD_CONSIGLIATA} caratteri."
    return None


def certificato_da_rifare(percorso: Path, nome: str) -> bool:
    """Rifarlo obbliga i colleghi a installarlo di nuovo: solo se non serve piu'."""
    from cryptography import x509

    if not percorso.exists() or not percorso.with_name("chiave.pem").exists():
        return True
    try:
        certificato = x509.load_pem_x509_certificate(percorso.read_bytes())
        nomi = certificato.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except (ValueError, x509.ExtensionNotFound):
        return True
    scade_presto = certificato.not_valid_after_utc - dt.datetime.now(dt.UTC) < dt.timedelta(days=RINNOVA_SOTTO_GIORNI)
    return scade_presto or nome not in nomi.get_values_for_type(x509.DNSName)


def crea_certificato(cartella: Path, nome: str, ip: str | None) -> None:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    chiave = ec.generate_private_key(ec.SECP256R1())
    soggetto = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, f"Ermes su {nome}"[:64])])
    nomi: list[x509.GeneralName] = [x509.DNSName(nome), x509.DNSName(f"{nome}.local")]
    if ip:
        nomi.append(x509.IPAddress(ipaddress.ip_address(ip)))
    adesso = dt.datetime.now(dt.UTC)
    certificato = (
        x509.CertificateBuilder()
        .subject_name(soggetto)
        .issuer_name(soggetto)
        .public_key(chiave.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(adesso - dt.timedelta(days=1))
        .not_valid_after(adesso + dt.timedelta(days=DURATA_GIORNI - 1))
        .add_extension(x509.SubjectAlternativeName(nomi), critical=False)
        # Non un'autorita': rubata la chiave, non si possono firmare altri siti.
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(chiave, hashes.SHA256())
    )
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / "chiave.pem").write_bytes(
        chiave.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
    )
    (cartella / "certificato.pem").write_bytes(certificato.public_bytes(serialization.Encoding.PEM))


def prepara_per_i_colleghi(radice: Path, nome: str, ip: str | None) -> str:
    """Scrive la cartella da dare ai colleghi e restituisce l'impronta del certificato."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization

    certificato = x509.load_pem_x509_certificate((cartella_rete(radice) / "certificato.pem").read_bytes())
    # SHA-1 perche' e' l'impronta che mostra la finestra di Windows.
    impronta = certificato.fingerprint(hashes.SHA1()).hex().upper()  # noqa: S303  # nosec B303
    leggibile = " ".join(impronta[i : i + 8] for i in range(0, 40, 8))
    cartella = cartella_colleghi(radice)
    cartella.mkdir(exist_ok=True)
    (cartella / "Ermes.cer").write_bytes(certificato.public_bytes(serialization.Encoding.DER))
    (cartella / "Collega questo PC a Ermes.bat").write_text(
        "@echo off\n"
        "echo Windows chiede se fidarsi del certificato di Ermes. L'identificazione deve essere:\n"
        f"echo {leggibile}\n"
        'certutil -user -addstore Root "%~dp0Ermes.cer"\n'
        "if errorlevel 1 (\n  echo Non riuscito: Ermes si apre lo stesso, ma il browser mostra un avviso.\n  pause\n)\n"
        f'start "" https://{nome}:{PORTA_RETE}/\n',
        encoding="ascii",
        newline="\r\n",
    )
    alternativa = f"Se non si apre, prova https://{ip}:{PORTA_RETE}/\n" if ip else ""
    (cartella / "Leggimi.txt").write_text(
        "ERMES SUL TUO PC\n\n"
        f"Indirizzo: https://{nome}:{PORTA_RETE}/\n{alternativa}\n"
        "Solo la prima volta, apri \"Collega questo PC a Ermes.bat\" e rispondi Si' se l'identificazione\n"
        f"che mostra Windows e' questa (fattela confermare a voce):\n{leggibile}\n\n"
        "Poi salva l'indirizzo fra i preferiti. Nome utente e password te li da' chi amministra Ermes.\n"
        f"Ermes risponde solo se il PC {nome} e' acceso, con Ermes aperto, e sei nella stessa rete.\n",
        encoding="utf-8-sig",
        newline="\r\n",
    )
    return leggibile


# ── Windows Firewall ──


def _netsh() -> str:
    return str(Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "netsh.exe")


def parametri_regola(programma: str) -> str:
    return (
        f'advfirewall firewall add rule name="{REGOLA}" dir=in action=allow protocol=TCP '
        f'localport={PORTA_RETE} remoteip=localsubnet profile=private,domain program="{programma}"'
    )


def regola_presente() -> bool:
    comando = [_netsh(), "advfirewall", "firewall", "show", "rule", f"name={REGOLA}"]
    return subprocess.run(comando, capture_output=True, check=False).returncode == 0


def _netsh_amministratore(parametri: str) -> bool:
    """Windows chiede il permesso all'amministratore. False se viene negato."""
    stringa = parametri.replace("'", "''")
    comando = (
        f"try {{ exit (Start-Process '{_netsh()}' '{stringa}' -Verb RunAs -WindowStyle Hidden -Wait -PassThru).ExitCode }}"
        " catch { exit 1 }"
    )
    return subprocess.run(["powershell", "-NoProfile", "-Command", comando], check=False).returncode == 0


def apri_firewall() -> None:
    if regola_presente():
        _netsh_amministratore(f'advfirewall firewall delete rule name="{REGOLA}"')
    # Con un ambiente virtuale il processo vero e' l'interprete di base.
    programma = str(getattr(sys, "_base_executable", "") or sys.executable)
    if not _netsh_amministratore(parametri_regola(programma)) or not regola_presente():
        raise ReteNonAttivabileError(
            "Windows Firewall non e' stato aperto: serve il permesso di un amministratore del computer."
        )


def rete_pubblica() -> bool:
    """Vero se Windows considera pubbliche tutte le reti collegate: la regola non vale."""
    comando = "(Get-NetConnectionProfile).NetworkCategory -join ','"
    esito = subprocess.run(
        ["powershell", "-NoProfile", "-Command", comando], capture_output=True, text=True, check=False
    )
    reti = [r for r in esito.stdout.strip().split(",") if r]
    return bool(reti) and all(r == "Public" for r in reti)


# ── Attivare e disattivare ──


def attiva(radice: Path, password: str, *, firewall: bool = True) -> dict[str, Any]:
    problema = problema_password(password)
    if problema:
        raise ReteNonAttivabileError(problema)
    nome, ip = nome_pc(), indirizzo_ip()
    cartella = cartella_rete(radice)
    nuovo = certificato_da_rifare(cartella / "certificato.pem", nome)
    if nuovo:
        crea_certificato(cartella, nome, ip)
    impronta = prepara_per_i_colleghi(radice, nome, ip)
    if firewall:
        apri_firewall()
    dati = {"indirizzo": f"https://{nome}:{PORTA_RETE}"}
    # Per ultimo: se qualcosa sopra non riesce, Ermes resta chiuso alla rete.
    file_attivo(radice).write_text(json.dumps(dati), encoding="utf-8")
    return dati | {"ip": ip, "impronta": impronta, "certificato_nuovo": nuovo}


def disattiva(radice: Path, *, firewall: bool = True) -> bool:
    """Il certificato resta: riattivando, i colleghi non devono reinstallarlo."""
    file_attivo(radice).unlink(missing_ok=True)
    return not (firewall and regola_presente()) or _netsh_amministratore(
        f'advfirewall firewall delete rule name="{REGOLA}"'
    )


# ── Il server ──


def senza_hsts(app: Any) -> Any:
    """Toglie Strict-Transport-Security dall'ingresso di rete.

    Con un certificato fatto in casa il browser ricorderebbe per un anno di
    rifiutare quel PC: alla scadenza i colleghi resterebbero fuori senza poter
    proseguire, e si romperebbero altri servizi http con lo stesso nome.
    """

    async def filtrata(scope: Any, receive: Any, send: Any) -> None:
        async def invia(messaggio: Any) -> None:
            if messaggio["type"] == "http.response.start":
                messaggio["headers"] = [
                    (n, v) for n, v in messaggio.get("headers", []) if n.lower() != b"strict-transport-security"
                ]
            await send(messaggio)

        await app(scope, receive, invia)

    return filtrata


def apri_porta(indirizzo: str, porta: int) -> socket.socket:
    presa = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # Su Windows, senza, un altro programma potrebbe mettersi sulla stessa porta.
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            presa.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        presa.bind((indirizzo, porta))
    except OSError:
        presa.close()
        raise
    return presa


async def servi(
    app: Any, cartella: Path, porta_locale: int, presa_rete: socket.socket | None, pronto: Any = None
) -> None:
    """Due ingressi, una sola applicazione: avvio e arresto seguono quello locale."""
    import contextlib

    import uvicorn

    class SenzaSegnali(uvicorn.Server):
        def capture_signals(self) -> Any:  # Ctrl+C lo gestisce il server locale
            return contextlib.nullcontext()

    locale = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=porta_locale))
    compito = asyncio.create_task(locale.serve())
    while not locale.started and not compito.done():
        await asyncio.sleep(0.1)
    rete = compito_rete = None
    if locale.started and presa_rete is not None:
        rete = SenzaSegnali(
            uvicorn.Config(
                senza_hsts(app),
                lifespan="off",  # gia' eseguito dal server locale
                proxy_headers=False,  # chi chiama dalla rete non puo' dichiarare un altro indirizzo
                ssl_certfile=str(cartella / "certificato.pem"),
                ssl_keyfile=str(cartella / "chiave.pem"),
            )
        )
        compito_rete = asyncio.create_task(rete.serve(sockets=[presa_rete]))
    if pronto is not None:
        pronto(locale, rete)
    try:
        await compito
    finally:
        if rete is not None and compito_rete is not None:
            rete.should_exit = True
            await asyncio.gather(compito_rete, return_exceptions=True)
    if not locale.started:
        raise SystemExit(3)


def avvia(radice: Path) -> None:
    """Se la rete non si puo' aprire, Ermes parte lo stesso su questo PC."""
    dati = json.loads(file_attivo(radice).read_text(encoding="utf-8"))
    os.environ.setdefault("ERMES_PUBLIC_URL", dati["indirizzo"])
    from api import app
    from config import cfg

    presa = None
    problema = problema_password(cfg.ADMIN_PASSWORD)
    if problema is None:
        try:
            presa = apri_porta("0.0.0.0", PORTA_RETE)  # nosec B104: solo https, e il firewall limita alla rete locale
        except OSError as errore:
            problema = f"la porta {PORTA_RETE} non si apre ({errore})"
    if problema:
        print(f"ATTENZIONE: Ermes non e' raggiungibile dagli altri PC: {problema}", file=sys.stderr, flush=True)
    asyncio.run(servi(app, cartella_rete(radice), PORTA_LOCALE, presa))


# ── Console ──


def _mostra(esito: dict[str, Any], radice: Path) -> None:
    print("\nFatto. Chiudi Ermes dall'icona vicino all'orologio e riaprilo.\n")
    print(f"Indirizzo per i colleghi: {esito['indirizzo']}/")
    if esito["ip"]:
        print(f"Se non si apre:           https://{esito['ip']}:{PORTA_RETE}/")
    print(f"\nDai ai colleghi questa cartella (per esempio su una chiavetta): {cartella_colleghi(radice)}")
    print(f"Identificazione del certificato, da confermare a voce: {esito['impronta']}")
    print("Gli accessi si creano in Ermes, nella pagina 'Accessi e chiavi API'.")
    print("Ermes risponde solo finche' questo PC e' acceso, non sospeso, con Ermes aperto.")


def _esegui(args: argparse.Namespace, radice: Path) -> int:
    azione = "attiva" if args.attiva else "disattiva" if args.disattiva else ""
    if not azione:
        acceso = file_attivo(radice).exists()
        print("Ermes dagli altri PC dell'ufficio: " + ("ATTIVO" if acceso else "spento"))
        if not acceso:
            print(
                "\nAttivandolo, chi e' nella stessa rete puo' aprire la pagina di accesso di Ermes. Entra solo chi\n"
                "ha un nome utente e una password. Windows chiedera' il permesso di un amministratore.\n"
                "Non farlo su una rete usata anche da estranei, per esempio il Wi-Fi degli ospiti."
            )
        if input(f"\nVuoi {'spegnerlo' if acceso else 'attivarlo'}? [s/n]: ").strip().lower() not in {"s", "si", "sì"}:
            print("Nessuna modifica.")
            return 0
        azione = "disattiva" if acceso else "attiva"
    if azione == "disattiva":
        if not disattiva(radice, firewall=not args.senza_firewall):
            print(f"La regola '{REGOLA}' e' rimasta in Windows Firewall: toglila come amministratore.")
        print("Spento. Chiudi Ermes dall'icona vicino all'orologio e riaprilo.")
        return 0
    from config import cfg

    try:
        esito = attiva(radice, cfg.ADMIN_PASSWORD, firewall=not args.senza_firewall)
    except ReteNonAttivabileError as errore:
        print(f"Non attivato: {errore}", file=sys.stderr)
        return 2
    _mostra(esito, radice)
    if not args.senza_firewall and rete_pubblica():
        print(
            "\nATTENZIONE: Windows considera pubblica la rete di questo PC, quindi i colleghi non entrano.\n"
            "Se e' la rete dell'ufficio: Impostazioni, Rete e Internet, Proprieta', scegli 'Rete privata'."
        )
    return 0


def main(argv: list[str] | None = None, radice: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description="Ermes dagli altri PC dell'ufficio.")
    gruppo = parser.add_mutually_exclusive_group()
    gruppo.add_argument("--attiva", action="store_true")
    gruppo.add_argument("--disattiva", action="store_true")
    gruppo.add_argument("--avvia", action="store_true", help="Avvia il server (lo usa Ermes.exe).")
    parser.add_argument("--senza-firewall", action="store_true", help="Il firewall lo gestisce l'IT.")
    parser.add_argument("--pausa", action="store_true", help="Aspetta Invio prima di chiudere (menu Start).")
    args = parser.parse_args(argv)
    if args.avvia:
        avvia(radice)
        return 0
    try:
        return _esegui(args, radice)
    finally:
        if args.pausa:
            input("\nPremi Invio per chiudere.")


if __name__ == "__main__":
    raise SystemExit(main())
