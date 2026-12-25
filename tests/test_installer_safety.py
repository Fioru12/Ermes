"""L'installer non deve mai portare con se' segreti, dati o ambienti virtuali dello sviluppatore.

Una revisione ha trovato che lo script impacchettava il `.env` vero (chiavi e password), la cartella
`data/` (database e utenti) e `.venv-ermes`. Chi installava l'app riceveva i segreti di chi l'aveva
compilata. Ora il contenuto lo sceglie `prepara_pacchetto.py`: si provano le sue regole.
"""

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "scripts" / "installer"
ISS = INSTALLER / "ermes_setup.iss"
sys.path.insert(0, str(INSTALLER))
import prepara_pacchetto as pacchetto  # noqa: E402


def test_the_setup_script_packs_only_the_checked_folder():
    """Una seconda riga Source aggirerebbe il controllo sui file vietati."""
    fonti = re.findall(r'^Source:\s*"([^"]+)"', ISS.read_text(encoding="utf-8"), re.MULTILINE)
    assert fonti == [r"{#Pacchetto}\*"]
    assert r'#define Pacchetto "..\..\build\installer"' in ISS.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "relativo",
    [
        ".env",
        ".env.monitoring",
        "LOCAL_LOGIN.txt",
        "data/users.json",
        "storage/libraries/a.pdf",
        "security/token.txt",
        "logs/app.txt",
        "backups/b.tar.gz",
        ".venv-ermes/Scripts/python.exe",
        "core/copia.sqlite3",
        "config/chiave.pem",
    ],
)
def test_secrets_and_data_stop_the_build(tmp_path, relativo):
    percorso = tmp_path / relativo
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text("x", encoding="utf-8")
    assert relativo in pacchetto.percorsi_vietati(tmp_path)


def test_ordinary_files_do_not_stop_the_build(tmp_path):
    for relativo in (".env.example", "api/security/x.py", "python/Lib/site-packages/certifi/cacert.pem"):
        percorso = tmp_path / relativo
        percorso.parent.mkdir(parents=True, exist_ok=True)
        percorso.write_text("x", encoding="utf-8")
    assert pacchetto.percorsi_vietati(tmp_path) == []


def test_the_application_code_is_complete_and_only_tracked_files_are_copied():
    file = pacchetto.file_tracciati()
    cartelle = {f.split("/")[0] for f in file}
    # `core` e `config` sono importati dall'API: senza, l'app installata non parte
    assert {"api", "core", "config", "scripts"} <= cartelle
    assert {"requirements.txt", ".env.example", "LICENSE", "THIRD_PARTY_NOTICES.md"} <= set(file)
    assert ".env" not in file


def test_development_tools_stay_out_and_product_libraries_stay_in():
    righe = pacchetto.requisiti_del_pacchetto((ROOT / "requirements.txt").read_text(encoding="utf-8")).splitlines()
    assert not [r for r in righe if r.startswith(("pytest-", "pytest=", "psycopg"))]
    assert [r for r in righe if r.startswith("pytesseract==")]
    assert [r for r in righe if r.startswith("fastapi==")]


def test_copyleft_components_are_refused():
    assert pacchetto.licenza_vietata("GNU Lesser General Public License (LGPL) 2.1")
    assert pacchetto.licenza_vietata("GPL-3.0-only")
    assert not pacchetto.licenza_vietata("Apache License, Version 2.0")


def test_the_installer_has_the_same_version_as_the_application():
    versione = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.MULTILINE)
    assert versione
    assert f'#define MyAppVersion "{versione.group(1)}"' in ISS.read_text(encoding="utf-8")


def test_warnings_of_the_model_choice_reach_the_installer(tmp_path, monkeypatch):
    """La finestra di configure_ai si chiude da sola: gli avvisi devono restare leggibili."""
    from scripts import configure_ai

    monkeypatch.setattr(configure_ai, "ollama_installato", lambda: False)
    avvisi = tmp_path / "avvisi.txt"
    comune = ["--env", str(tmp_path / ".env"), "--file-avvisi", str(avvisi)]
    assert configure_ai.main(["--modo", "estratti", *comune]) == 0
    assert not avvisi.exists()
    assert configure_ai.main(["--modo", "locale", *comune]) == 0
    assert "Ollama non e' installato" in avvisi.read_text(encoding="utf-8-sig")


def test_only_serious_python_vulnerabilities_are_reported():
    risposta = {
        "vulns": [
            {"id": "B", "database_specific": {"severity": "Critical"}},
            {"id": "A", "database_specific": {"severity": "High"}},
            {"id": "C", "database_specific": {"severity": "Medium"}},
            {"id": "D"},
        ]
    }
    assert pacchetto.avvisi_python(risposta) == ["A", "B"]
    assert pacchetto.avvisi_python({}) == []


def test_start_menu_choice_waits_before_closing(tmp_path, monkeypatch):
    from scripts import configure_ai

    risposte = iter(["1", ""])
    monkeypatch.setattr("builtins.input", lambda _="": next(risposte))
    assert configure_ai.main(["--pausa", "--env", str(tmp_path / ".env")]) == 0
    assert "ERMES_LIBRARY_ASSISTANT_MODE=evidence_only" in (tmp_path / ".env").read_text(encoding="utf-8")
    assert next(risposte, None) is None
