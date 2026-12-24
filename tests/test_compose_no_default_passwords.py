"""I file compose non devono contenere password predefinite note.

Una password come "minioadmin" o "admin123" e' la prima cosa che si prova
contro un servizio esposto. Se manca nel .env, il servizio deve non partire,
non partire con quella nota.
"""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
KNOWN_DEFAULTS = {"minioadmin", "admin123", "admin", "password", "changeme", "secret", "ermes_change_me"}
SECRET_NAME = re.compile(r"(PASSWORD|SECRET)", re.IGNORECASE)


def _env_entries():
    for path in sorted(ROOT.glob("docker-compose*.yml")):
        services = yaml.safe_load(path.read_text(encoding="utf-8")).get("services", {})
        for name, service in services.items():
            env = service.get("environment", [])
            if isinstance(env, dict):
                env = [f"{k}={v}" for k, v in env.items()]
            for item in env:
                yield pytest.param(str(item), id=f"{path.name}:{name}:{str(item).split('=')[0]}")


@pytest.mark.parametrize("item", list(_env_entries()))
def test_no_known_default_password(item):
    key, _, value = item.partition("=")
    if not SECRET_NAME.search(key) and "ACCESS_KEY" not in key:
        return
    default = re.search(r"\$\{[^}:]+:-([^}]*)\}", value)
    literal = value if default is None and "${" not in value else (default.group(1) if default else "")
    assert literal.strip().lower() not in KNOWN_DEFAULTS, item
