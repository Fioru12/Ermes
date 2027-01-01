"""Il link monouso con cui ognuno sceglie la propria password (voce C-30)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from api import app
from api.auth import session_store
from config import cfg
from core import governance
from core.rate_limiter import get_rate_limiter

ADMIN = {"username": "capo", "password": "StrongAdmin!123"}
NUOVA = "Personale!2026"


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    test_cfg = cfg.replace(
        BASE_DIR=str(tmp_path), API_KEY="", ADMIN_USERNAME="capo", ADMIN_PASSWORD=ADMIN["password"]
    )
    for target in ("config.cfg", "api.auth.cfg", "api.users.cfg"):
        monkeypatch.setattr(target, test_cfg)
    session_store.clear()
    get_rate_limiter().reset()
    capo = TestClient(app)
    assert capo.post("/api/auth/login", json=ADMIN).status_code == 200
    yield capo, test_cfg
    session_store.clear()
    get_rate_limiter().reset()


def _usa(token, password=None):
    return TestClient(app).post("/api/auth/password-link", json={"token": token, "password": password})


def _entra(password, username="maria"):
    return TestClient(app).post("/api/auth/login", json={"username": username, "password": password}).status_code


def _crea(capo):
    risposta = capo.post("/api/accounts", json={"username": "maria", "role": "editor"})
    assert risposta.status_code == 200
    return risposta.json()["password_link_token"]


def test_a_new_person_chooses_the_password_and_the_link_works_once(ambiente):
    capo, test_cfg = ambiente
    token = _crea(capo)
    # Il codice non resta ne' nel file degli utenti ne' nel registro.
    with open(test_cfg.USERS_FILE, encoding="utf-8") as utenti, open(test_cfg.AUDIT_FILE, encoding="utf-8") as registro:
        assert token not in utenti.read() + registro.read()

    assert _usa(token).json() == {"username": "maria"}
    assert _usa(token, "debole12").status_code == 422
    assert _usa(token, NUOVA).status_code == 200
    assert _entra(NUOVA) == 200

    assert _usa(token, "Altra!Password9").status_code == 410
    assert _usa(token).status_code == 410
    assert _entra(NUOVA) == 200


def test_a_forgotten_password_is_replaced_and_open_sessions_are_closed(ambiente):
    capo, _cfg = ambiente
    _usa(_crea(capo), NUOVA)
    maria = TestClient(app)
    maria.post("/api/auth/login", json={"username": "maria", "password": NUOVA})
    assert maria.get("/api/auth/me").status_code == 200

    token = capo.post("/api/accounts/maria/password-link").json()["password_link_token"]
    assert _entra(NUOVA) == 200  # la vecchia vale finche' il link non e' usato
    assert _usa(token, "Altra!Password9").status_code == 200

    assert maria.get("/api/auth/me").status_code == 401
    assert (_entra(NUOVA), _entra("Altra!Password9")) == (401, 200)


@pytest.mark.parametrize("motivo", ["scaduto", "link nuovo", "password a mano", "disattivato"])
def test_a_link_stops_working(ambiente, monkeypatch, motivo):
    capo, _cfg = ambiente
    token = _crea(capo)
    if motivo == "scaduto":

        class Dopo(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.now(UTC) + timedelta(hours=governance.PASSWORD_LINK_HOURS, minutes=1)

        monkeypatch.setattr(governance, "datetime", Dopo)
    elif motivo == "link nuovo":
        assert capo.post("/api/accounts/maria/password-link").status_code == 200
    elif motivo == "password a mano":
        assert capo.patch("/api/accounts/maria", json={"password": NUOVA}).status_code == 200
    else:
        # Riattivare l'account non deve riportare in vita il link.
        assert capo.patch("/api/accounts/maria", json={"active": False}).status_code == 200
        assert capo.post("/api/accounts/maria/password-link").status_code == 404
        assert capo.patch("/api/accounts/maria", json={"active": True}).status_code == 200

    assert _usa(token, "Altra!Password9").status_code == 410


def test_only_an_administrator_prepares_links_and_not_for_the_first_admin(ambiente):
    capo, _cfg = ambiente
    _usa(_crea(capo), NUOVA)
    maria = TestClient(app)
    maria.post("/api/auth/login", json={"username": "maria", "password": NUOVA})

    assert maria.post("/api/accounts/maria/password-link").status_code == 403
    assert TestClient(app).post("/api/accounts/maria/password-link").status_code == 401
    assert capo.post("/api/accounts/capo/password-link").status_code == 400
    assert capo.post("/api/accounts/nessuno/password-link").status_code == 404


def test_guessing_links_is_slowed_down(ambiente):
    esiti = {_usa("x" * 43).status_code for _ in range(61)}
    assert esiti == {410, 429}


def test_the_link_uses_the_address_other_people_can_reach(ambiente, monkeypatch):
    """Chi amministra lavora su 127.0.0.1: quel link, sul PC di un collega, non si apre."""
    capo, test_cfg = ambiente
    _crea(capo)
    assert "password_link_base" not in capo.post("/api/accounts/maria/password-link").json()
    monkeypatch.setattr("api.users.cfg", test_cfg.replace(PUBLIC_URL="https://pc-ufficio:8543"))
    risposta = capo.post("/api/accounts/maria/password-link").json()
    assert risposta["password_link_base"] == "https://pc-ufficio:8543"
