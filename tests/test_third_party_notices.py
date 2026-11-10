"""L'inventario delle licenze deve descrivere le dipendenze che ci sono.

Trovato l'11 settembre 2026 controllando le licenze: THIRD_PARTY_NOTICES.md
dichiarava di essere generato, ma lo script non esisteva e il file era scritto
a mano. Quando `psycopg` e' stato aggiunto a requirements.txt nessuno lo ha
aggiornato, e il file affermava in grassetto:

    "Every declared dependency is under a permissive license (MIT,
    BSD-3-Clause, Apache-2.0 or ISC). None imposes a copyleft obligation."

Falso: psycopg e' LGPL-3.0. Quattro dipendenze mancavano del tutto
(PyJWT, prometheus-client, psycopg, pytest-benchmark).

Un inventario delle licenze e' una dichiarazione legale su cui un'azienda
decide se puo' adottare il prodotto: una sua affermazione sbagliata e' peggio
di un test rosso, perche' nessuno la verifica finche' non e' tardi.
"""

import importlib.metadata as md
import json
import pathlib
import re

import pytest

RADICE = pathlib.Path(__file__).resolve().parents[1]
NOTICES = RADICE / "THIRD_PARTY_NOTICES.md"

# Le stesse del generatore. Duplicate di proposito: se qualcuno allargasse la
# lista nel generatore per far sparire un'eccezione, questo test non lo
# seguirebbe in silenzio.
PERMISSIVE = (
    "mit",
    "bsd",
    "apache",
    "isc",
    "0bsd",
    "unlicense",
    "zlib",
    "python software foundation",
    "psf",
    "python-2.0",
    "blueoak",
    "cc0",
)


def _dichiarate(solo_questa_piattaforma: bool = False) -> list[str]:
    """Nomi in requirements.txt. Con `solo_questa_piattaforma` esclude quelli
    il cui marcatore non vale qui (pywin32 su Linux): non sono installati, e
    leggerne la licenza farebbe saltare l'intero test invece di quella riga."""
    from packaging.markers import Marker

    nomi = []
    for riga in (RADICE / "requirements.txt").read_text(encoding="utf-8").splitlines():
        riga = riga.split("#")[0].strip()
        if not riga or riga.startswith("-"):
            continue
        requisito, _, marcatore = riga.partition(";")
        if solo_questa_piattaforma and marcatore.strip() and not Marker(marcatore.strip()).evaluate():
            continue
        nomi.append(re.split(r"[=<>!\[]", requisito)[0].strip())
    return sorted(set(nomi), key=str.lower)


def _licenza(nome: str) -> str:
    try:
        dist = md.distribution(nome)
    except md.PackageNotFoundError:
        pytest.skip(f"{nome} non installata in questo ambiente")
    meta = dist.metadata
    for chiave in ("License-Expression", "License"):
        valore = (meta.get(chiave) or "").strip()
        if valore and len(valore) < 80:
            return valore
    classifier = [c.split("::")[-1].strip() for c in (meta.get_all("Classifier") or []) if c.startswith("License ::")]
    return " / ".join(classifier) if classifier else ""


def test_every_declared_dependency_appears_in_the_inventory():
    testo = NOTICES.read_text(encoding="utf-8")

    mancanti = [nome for nome in _dichiarate() if f"`{nome}`" not in testo]

    assert mancanti == [], (
        "Dipendenze in requirements.txt assenti da THIRD_PARTY_NOTICES.md: "
        + ", ".join(mancanti)
        + ". Rigenera con scripts/generate_third_party_notices.py."
    )


def test_the_inventory_does_not_claim_every_dependency_is_permissive_unless_true():
    """La riga che era falsa. Se torna, questo test la becca."""
    testo = NOTICES.read_text(encoding="utf-8")
    non_permissive = [n for n in _dichiarate(True) if (lic := _licenza(n)) and not any(p in lic.lower() for p in PERMISSIVE)]

    if non_permissive:
        assert "Every declared dependency is under a permissive license" not in testo, (
            "L'inventario afferma che tutte le dipendenze sono permissive, ma non lo sono: "
            + ", ".join(non_permissive)
        )
        assert "None imposes a copyleft obligation" not in testo


def test_non_permissive_dependencies_are_named_in_the_inventory():
    """Non basta togliere l'affermazione falsa: chi valuta deve poter vedere
    quali sono le eccezioni e dove si applicano."""
    testo = NOTICES.read_text(encoding="utf-8")

    for nome in _dichiarate(True):
        licenza = _licenza(nome)
        if licenza and not any(p in licenza.lower() for p in PERMISSIVE):
            assert f"`{nome}`" in testo, f"{nome} ({licenza}) non compare nell'inventario"
            assert "Licence summary" in testo, "manca la sezione che elenca le eccezioni"


def test_the_sbom_covers_the_declared_dependencies():
    """L'SBOM era fermo al 20 agosto 2026 con 21 componenti, quattro in meno di
    requirements.txt. Un SBOM incompleto e' peggio di uno assente: chi lo
    scansiona per le CVE crede di aver coperto tutto."""
    sbom = json.loads((RADICE / "sbom.json").read_text(encoding="utf-8"))
    presenti = {str(c.get("name", "")).lower() for c in sbom.get("components", [])}

    mancanti = [n for n in _dichiarate() if n.lower() not in presenti]

    assert mancanti == [], (
        "Dipendenze assenti da sbom.json: "
        + ", ".join(mancanti)
        + ". Rigenera: python -m cyclonedx_py requirements requirements.txt "
        "-o sbom.json --output-format JSON"
    )


def test_the_project_license_and_the_notice_agree():
    """LICENSE (PolyForm Noncommercial 1.0.0) e NOTICE devono dichiarare la stessa licenza e
    NOTICE deve nominare il titolare con la riga "Required Notice:", che la licenza chiede di
    conservare in ogni copia."""
    licenza = (RADICE / "LICENSE").read_text(encoding="utf-8")
    notice = (RADICE / "NOTICE").read_text(encoding="utf-8")

    assert licenza.startswith("# PolyForm Noncommercial License 1.0.0")
    assert "PolyForm Noncommercial License 1.0.0" in notice
    assert re.search(r"^Required Notice: Copyright \(c\) \d{4} \S+", notice, re.M), (
        "manca la riga Required Notice in NOTICE"
    )


def test_the_license_file_is_the_complete_unaltered_polyform_text():
    """LICENSE deve essere il testo ufficiale PolyForm Noncommercial 1.0.0, intero: un testo
    tagliato o modificato non e' piu' quella licenza. Il titolare del copyright va in NOTICE."""
    licenza = (RADICE / "LICENSE").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert "https://polyformproject.org/licenses/noncommercial/1.0.0" in licenza
    for titolo in (
        "Acceptance", "Copyright License", "Distribution License", "Notices",
        "Changes and New Works License", "Patent License", "Noncommercial Purposes",
        "Personal Uses", "Noncommercial Organizations", "Fair Use", "No Other Rights",
        "Patent Defense", "Violations", "No Liability", "Definitions",
    ):
        assert f"## {titolo}\n" in licenza, f"manca la sezione {titolo}"
    assert "As far as the law allows, the software comes as is" in licenza
    assert len(licenza.splitlines()) >= 70, "testo della licenza incompleto"


def test_the_package_metadata_declare_the_same_license():
    """pyproject.toml e frontend/package.json devono dire quello che dice LICENSE."""
    assert 'license = "PolyForm-Noncommercial-1.0.0"' in (RADICE / "pyproject.toml").read_text(encoding="utf-8")
    pacchetto = (RADICE / "frontend" / "package.json").read_text(encoding="utf-8")
    assert '"license": "PolyForm-Noncommercial-1.0.0"' in pacchetto
