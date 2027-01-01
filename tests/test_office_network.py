"""Ermes aperto agli altri PC dell'ufficio: solo cifrato, e chiuso se manca una condizione."""

import asyncio
import json
import ssl
from pathlib import Path

import httpx
import pytest
from cryptography import x509

from scripts import rete_ufficio as rete

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "una-password-lunga-e-casuale-7391"


@pytest.fixture(autouse=True)
def pc(monkeypatch):
    monkeypatch.setattr(rete.socket, "gethostname", lambda: "PC-Ufficio")
    monkeypatch.setattr(rete, "indirizzo_ip", lambda: "192.168.1.20")


def _certificato(radice):
    return x509.load_pem_x509_certificate((rete.cartella_rete(radice) / "certificato.pem").read_bytes())


def test_the_certificate_is_only_good_for_this_computer(tmp_path):
    esito = rete.attiva(tmp_path, PASSWORD, firewall=False)
    assert esito["indirizzo"] == "https://pc-ufficio:8543"
    estensioni = _certificato(tmp_path).extensions
    # Chi lo installa fra i certificati fidati non deve fidarsi di altri siti.
    assert estensioni.get_extension_for_class(x509.BasicConstraints).value.ca is False
    nomi = estensioni.get_extension_for_class(x509.SubjectAlternativeName).value
    assert nomi.get_values_for_type(x509.DNSName) == ["pc-ufficio", "pc-ufficio.local"]


def test_colleagues_never_receive_the_private_key(tmp_path):
    rete.attiva(tmp_path, PASSWORD, firewall=False)
    file = list(rete.cartella_colleghi(tmp_path).iterdir())
    assert {f.name for f in file} == {"Ermes.cer", "Collega questo PC a Ermes.bat", "Leggimi.txt"}
    assert not [f for f in file if b"PRIVATE KEY" in f.read_bytes()]


def test_turning_it_off_and_on_keeps_the_certificate_but_a_new_name_replaces_it(tmp_path, monkeypatch):
    rete.attiva(tmp_path, PASSWORD, firewall=False)
    primo = _certificato(tmp_path).serial_number
    rete.disattiva(tmp_path, firewall=False)
    assert not rete.file_attivo(tmp_path).exists()
    assert rete.attiva(tmp_path, PASSWORD, firewall=False)["certificato_nuovo"] is False
    assert _certificato(tmp_path).serial_number == primo
    monkeypatch.setattr(rete.socket, "gethostname", lambda: "altro-nome")
    assert rete.attiva(tmp_path, PASSWORD, firewall=False)["certificato_nuovo"] is True


@pytest.mark.parametrize("password", ["", "CHANGE_ME", "admin", "corta"])
def test_a_weak_admin_password_keeps_it_closed(tmp_path, password):
    with pytest.raises(rete.ReteNonAttivabileError, match="password"):
        rete.attiva(tmp_path, password, firewall=False)
    assert not rete.file_attivo(tmp_path).exists()


def test_without_the_firewall_permission_it_stays_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(rete, "regola_presente", lambda: False)
    monkeypatch.setattr(rete, "_netsh_amministratore", lambda _: False)
    with pytest.raises(rete.ReteNonAttivabileError, match="amministratore"):
        rete.attiva(tmp_path, PASSWORD)
    assert not rete.file_attivo(tmp_path).exists()


def test_the_firewall_rule_excludes_public_networks_and_other_subnets():
    regola = rete.parametri_regola(r"C:\Prova con spazi\python.exe")
    assert "remoteip=localsubnet" in regola
    assert "profile=private,domain" in regola
    assert r'program="C:\Prova con spazi\python.exe"' in regola


def test_a_computer_name_that_cannot_be_an_address_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(rete.socket, "gethostname", lambda: "pc&calc")
    with pytest.raises(rete.ReteNonAttivabileError, match="nome"):
        rete.attiva(tmp_path, PASSWORD, firewall=False)


async def _app(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            messaggio = await receive()
            await send({"type": messaggio["type"] + ".complete"})
            if messaggio["type"] == "lifespan.shutdown":
                return
    corpo = json.dumps({"schema": scope["scheme"], "client": scope["client"][0]}).encode()
    intestazioni = [(b"strict-transport-security", b"max-age=31536000"), (b"x-prova", b"1")]
    await send({"type": "http.response.start", "status": 200, "headers": intestazioni})
    await send({"type": "http.response.body", "body": corpo})


def test_the_network_entrance_is_encrypted_and_the_local_one_is_unchanged(tmp_path):
    rete.attiva(tmp_path, PASSWORD, firewall=False)
    cartella = rete.cartella_rete(tmp_path)
    presa = rete.apri_porta("127.0.0.1", 0)
    porta_rete = presa.getsockname()[1]
    with rete.apri_porta("127.0.0.1", 0) as libera:
        porta_locale = libera.getsockname()[1]
    visto = {}

    async def prova():
        server = {}
        compito = asyncio.create_task(
            rete.servi(_app, cartella, porta_locale, presa, lambda locale, lan: server.update(locale=locale, lan=lan))
        )
        while not server or not server["lan"].started:
            assert not compito.done(), compito
            await asyncio.sleep(0.05)
        fiducia = ssl.create_default_context(cafile=str(cartella / "certificato.pem"))
        async with httpx.AsyncClient(verify=fiducia, trust_env=False) as client:
            visto["locale"] = await client.get(f"http://127.0.0.1:{porta_locale}/")
            visto["rete"] = await client.get(
                f"https://127.0.0.1:{porta_rete}/",
                headers={"Host": "pc-ufficio", "X-Forwarded-For": "10.9.9.9"},
                extensions={"sni_hostname": "pc-ufficio"},
            )
            with pytest.raises(httpx.HTTPError):
                await client.get(f"http://127.0.0.1:{porta_rete}/")
        server["locale"].should_exit = True
        await asyncio.wait_for(compito, 20)

    asyncio.run(prova())
    assert visto["locale"].json()["schema"] == "http"
    assert visto["rete"].json() == {"schema": "https", "client": "127.0.0.1"}  # non l'indirizzo dichiarato
    assert "strict-transport-security" not in visto["rete"].headers
    assert visto["rete"].headers["x-prova"] == "1"


def test_the_launcher_looks_for_the_file_the_script_writes():
    sorgente = (ROOT / "scripts" / "launcher" / "ErmesLauncher.cs").read_text(encoding="utf-8")
    relativo = rete.file_attivo(Path("x")).relative_to("x")
    assert str(relativo).replace("/", "\\") in sorgente
    assert '"scripts\\\\rete_ufficio.py --avvia"' in sorgente
