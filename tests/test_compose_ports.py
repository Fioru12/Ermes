"""Le porte dei servizi interni restano sul computer che li ospita.

Ollama non chiede password, MinIO e Langfuse ne hanno una predefinita: con
"11434:11434" Docker li apre a tutta la rete. Da fuori devono essere
raggiungibili solo l'applicazione e il proxy pubblico.
"""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
# L'applicazione si usa dalla rete; caddy e' il profilo "public", scelto apposta.
OPEN_ON_PURPOSE = {"app", "caddy"}


def _published():
    for path in sorted(ROOT.glob("docker-compose*.yml")):
        services = yaml.safe_load(path.read_text(encoding="utf-8")).get("services", {})
        for name, service in services.items():
            for port in service.get("ports", []):
                yield pytest.param(name, str(port), id=f"{path.name}:{name}:{port}")


@pytest.mark.parametrize("service,port", list(_published()))
def test_internal_services_are_published_only_on_this_computer(service, port):
    if service in OPEN_ON_PURPOSE:
        return
    # Indirizzo fisso 127.0.0.1, o una variabile che per default vale quello.
    assert re.match(r"^(127\.0\.0\.1|\$\{[A-Z_]+_BIND:-127\.0\.0\.1\}):", port), port
