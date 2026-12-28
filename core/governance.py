"""
governance.py
Gestione utenti admin/viewer e audit log amministrativo.
"""

import contextlib
import hashlib
import hmac
import json
import logging
import os
import queue
import secrets
import socket
import tempfile
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from filelock import FileLock

_logger = logging.getLogger(__name__)

# RBAC — Per-user API Keys
# ============================================================
# Formato: security/api_keys.json
# {"keys": [{"key_hash": "...", "username": "...", "role": "admin|editor|viewer", "created_at": "..."}]}


def _get_api_keys_file() -> str:
    from config import cfg

    return os.path.join(cfg.SECURITY_DIR, "api_keys.json")


def _hash_api_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


_file_locks: dict[str, FileLock] = {}
_file_locks_guard = threading.Lock()


def _get_file_lock(lock_path: str, timeout: float = 10.0) -> FileLock:
    """Restituisce un'istanza singleton di FileLock per percorso canonico.

    Garantisce sia la rientranza all'interno dello stesso processo/thread,
    sia la mutua esclusione tra processi concorrenti.
    """
    canonical = os.path.abspath(lock_path)
    with _file_locks_guard:
        if canonical not in _file_locks:
            _file_locks[canonical] = FileLock(canonical, timeout=timeout)
        return _file_locks[canonical]


def _get_api_keys_lock() -> FileLock:
    from config import cfg

    lock_dir = cfg.SECURITY_DIR
    os.makedirs(lock_dir, exist_ok=True)
    return _get_file_lock(os.path.join(lock_dir, ".apikeys_lock"), timeout=10.0)


class _LazyApiKeysLock:
    def __enter__(self):
        return _get_api_keys_lock().__enter__()

    def __exit__(self, exc_type, exc_val, exc_tb):
        return _get_api_keys_lock().__exit__(exc_type, exc_val, exc_tb)


_api_keys_lock = _LazyApiKeysLock()


def _load_api_keys() -> dict:
    path = _get_api_keys_file()
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("keys"), list):
                    return data
        except Exception as ex:
            _logger.warning("Errore lettura api_keys: %s", ex)
    return {"keys": []}


def _save_api_keys(data: dict) -> None:
    path = _get_api_keys_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", dir=os.path.dirname(path), delete=False, encoding="utf-8", suffix=".tmp"
        ) as tmp:
            tmp_path = tmp.name
            json.dump(data, tmp, ensure_ascii=False, indent=2)
            tmp.flush()
        if os.path.exists(path):
            os.replace(path, path + ".bak")
        os.replace(tmp_path, path)
        if os.path.exists(path + ".bak"):
            with contextlib.suppress(BaseException):
                os.remove(path + ".bak")
    except Exception:
        if os.path.exists(tmp_path):
            with contextlib.suppress(BaseException):
                os.unlink(tmp_path)
        raise


def generate_api_key() -> str:
    """Genera una nuova API key casuale."""
    return "ermes_" + secrets.token_urlsafe(32)


def set_user_api_key(username: str, role: str = "viewer", api_key: str | None = None) -> str:
    """Crea o aggiorna una API key per un utente. Restituisce la key (mostrala una volta sola)."""
    if role not in {"admin", "editor", "viewer"}:
        raise ValueError(f"Ruolo non valido: {role}. Usa admin, editor o viewer.")

    key = api_key or generate_api_key()
    key_hash = _hash_api_key(key)

    with _api_keys_lock:
        data = _load_api_keys()
        existing = next((k for k in data["keys"] if k.get("username") == username), None)
        if existing:
            existing["key_hash"] = key_hash
            existing["role"] = role
            existing["updated_at"] = datetime.now(UTC).isoformat()
        else:
            data["keys"].append(
                {
                    "key_hash": key_hash,
                    "username": username,
                    "role": role,
                    "created_at": datetime.now(UTC).isoformat(),
                }
            )
        _save_api_keys(data)

    return key


def revoke_user_api_key(username: str) -> bool:
    """Rimuove la API key di un utente. Restituisce True se trovata."""
    with _api_keys_lock:
        data = _load_api_keys()
        before = len(data["keys"])
        data["keys"] = [k for k in data["keys"] if k.get("username") != username]
        if len(data["keys"]) < before:
            _save_api_keys(data)
            return True
        return False


def list_api_keys() -> list[dict]:
    """Restituisce lista utenti con API key (senza hash)."""
    data = _load_api_keys()
    return [
        {
            "username": k.get("username", ""),
            "role": k.get("role", "viewer"),
            "created_at": k.get("created_at", ""),
            "updated_at": k.get("updated_at", ""),
        }
        for k in data["keys"]
    ]


def authenticate_by_api_key(api_key: str) -> dict | None:
    """Autentica tramite API key. Restituisce {username, role} o None."""
    if not api_key:
        return None
    key_hash = _hash_api_key(api_key)
    data = _load_api_keys()
    for k in data.get("keys", []):
        if hmac.compare_digest(k.get("key_hash", ""), key_hash):
            return {"username": k.get("username", ""), "role": k.get("role", "viewer")}
    return None


# Gerarchia ruoli
ROLE_HIERARCHY = {"viewer": 0, "editor": 1, "admin": 2}


def has_min_role(user_role: str, min_role: str) -> bool:
    """Verifica che user_role sia >= min_role nella gerarchia."""
    return ROLE_HIERARCHY.get(user_role, -1) >= ROLE_HIERARCHY.get(min_role, 99)


# ============================================================
# AUDIT SECURITY - HMAC per integrità log
# ============================================================
# Valori che sembrano una chiave ma sono pubblici: il default storico del
# config e i segnaposto di .env.example. Firmare con uno di questi rende la
# firma HMAC una decorazione, perche' chiunque abbia il repository puo'
# fabbricare voci di audit che risultano valide.
_AUDIT_SECRET_PLACEHOLDERS = {
    "ermes-audit-secret-change-in-production",
    "change_me_to_audit_secret",
    "change_me",
    "changeme",
}


def _is_usable_audit_secret(value: str) -> bool:
    return bool(value.strip()) and value.strip().lower() not in _AUDIT_SECRET_PLACEHOLDERS


def _get_audit_secret() -> bytes:
    """Ritorna la secret key per HMAC audit. Usa cfg/env o persiste su security/.audit_secret.

    Un segnaposto viene trattato come "non configurato" e non come una
    chiave: e' il caso di chi copia .env.example senza modificarlo, cioe' il
    percorso piu' probabile in una prima installazione.
    """
    from config import cfg

    if cfg.AUDIT_SECRET:
        if _is_usable_audit_secret(cfg.AUDIT_SECRET):
            return str(cfg.AUDIT_SECRET).encode("utf-8")
        _logger.warning(
            "ERMES_AUDIT_SECRET e' un valore segnaposto pubblico: ignorato. "
            "Viene usata una chiave generata e persistita per questa installazione."
        )
    env_secret = os.environ.get("ERMES_AUDIT_SECRET", "")
    if _is_usable_audit_secret(env_secret):
        return env_secret.encode("utf-8")

    secret_file = os.path.join(cfg.SECURITY_DIR, ".audit_secret")
    if os.path.exists(secret_file):
        try:
            with open(secret_file, encoding="utf-8") as f:
                saved = f.read().strip()
        except OSError as errore:
            # NON si prosegue a generare una chiave nuova. Il codice
            # precedente ingoiava l'errore e cadeva nel ramo sottostante, che
            # sovrascrive il file: un blocco temporaneo (antivirus, backup)
            # bastava a distruggere la chiave e a far risultare manomesse tutte
            # le voci gia' firmate. Meglio fallire in modo rumoroso che
            # invalidare in silenzio il registro che serve proprio quando
            # qualcosa e' andato storto.
            raise RuntimeError(
                f"Chiave di firma dell'audit presente ma illeggibile ({secret_file}): {errore}. "
                "Non viene rigenerata, perche' sovrascriverla renderebbe non verificabili "
                "tutte le voci precedenti. Risolvi l'accesso al file e riavvia."
            ) from errore
        if saved:
            return saved.encode("utf-8")

    new_secret = secrets.token_hex(32)
    try:
        os.makedirs(os.path.dirname(secret_file), exist_ok=True)
        with open(secret_file, "w", encoding="utf-8") as f:
            f.write(new_secret)
    except Exception as ex:
        _logger.warning("Impossibile salvare .audit_secret persistente: %s", ex)
    return new_secret.encode("utf-8")


def _sign_audit_entry(entry_str: str) -> str:
    """Crea firma HMAC-SHA256 per un entry di audit."""
    return hmac.new(_get_audit_secret(), entry_str.encode("utf-8"), hashlib.sha256).hexdigest()


def _verify_audit_signature(entry: dict) -> bool:
    """Verifica la firma HMAC di un entry di audit."""
    if "signature" not in entry:
        return False
    stored_sig = entry.pop("signature")
    entry_str = json.dumps(entry, ensure_ascii=False)
    expected_sig = _sign_audit_entry(entry_str)
    return hmac.compare_digest(stored_sig, expected_sig)


# Lock per operazioni file users
_users_lock = threading.RLock()


def _get_users_lock(users_file: str) -> FileLock:
    canonical = os.path.abspath(users_file)
    lock_path = canonical + ".lock"
    os.makedirs(os.path.dirname(lock_path), exist_ok=True)
    return _get_file_lock(lock_path, timeout=10.0)


def _load_users(users_file: str) -> dict:
    with _users_lock, _get_users_lock(users_file):
        if os.path.exists(users_file):
            try:
                with open(users_file, encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict) and isinstance(data.get("users", []), list):
                        return data
            except Exception as ex:
                _logger.warning("_load_users: errore lettura %s: %s", users_file, ex)
        return {"users": []}


def _save_users(users_file: str, data: dict) -> None:
    """Salva file utenti in modo atomico usando tempfile + rename."""
    canonical = os.path.abspath(users_file)
    target_dir = os.path.dirname(canonical)
    with _users_lock, _get_users_lock(canonical):
        os.makedirs(target_dir, exist_ok=True)
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", dir=target_dir, delete=False, encoding="utf-8", suffix=".tmp"
            ) as tmp:
                tmp_path = tmp.name
                json.dump(data, tmp, ensure_ascii=False, indent=2)
                tmp.flush()
                with contextlib.suppress(AttributeError, OSError):
                    os.fsync(tmp.fileno())

            # Atomic rename (even on Windows)
            if os.path.exists(users_file):
                os.replace(users_file, users_file + ".bak")
            os.replace(tmp_path, users_file)
            if os.path.exists(users_file + ".bak"):
                with contextlib.suppress(BaseException):
                    os.remove(users_file + ".bak")
        except Exception as e:
            if tmp_path is not None and os.path.exists(tmp_path):
                with contextlib.suppress(BaseException):
                    os.unlink(tmp_path)
            _logger.error("_save_users: errore scrittura %s: %s", users_file, e)
            raise


_hash_lock = threading.Lock()


def _hash_password(password: str, salt: str) -> str:
    """Schema PRECEDENTE (SHA-256 salato, 5000 iterazioni): solo per verificare
    gli hash gia' salvati. Dal 18 settembre 2026 le password nuove e quelle
    verificate con successo passano ad Argon2id; nessun hash viene piu'
    scritto con questa funzione."""
    pwd_bytes = password.encode("utf-8")
    salt_bytes = (salt if salt else "ermes_fallback_salt").encode("utf-8")
    h = hashlib.sha256(salt_bytes + pwd_bytes).digest()
    for _ in range(5000):
        h = hashlib.sha256(h + salt_bytes + pwd_bytes).digest()
    return h.hex()


# Argon2id con i parametri predefiniti di argon2-cffi (t=3, m=64 MiB, p=4),
# che seguono la raccomandazione RFC 9106. La documentazione dichiarava
# "PBKDF2/Argon2" da prima che il codice lo facesse: ora lo fa.
_argon2 = PasswordHasher()
# Hash fittizio verificato quando l'utente non esiste, cosi' il tempo di
# risposta non rivela se il nome e' noto (stesso scopo del vecchio
# `_hash_password(password, salt_casuale)`).
_DUMMY_ARGON2_HASH = _argon2.hash("ermes-dummy-password-for-timing")


def _is_argon2(stored_hash: str) -> bool:
    return stored_hash.startswith("$argon2")


def _new_password_hash(password: str) -> str:
    return _argon2.hash(password)


def _verify_password(password: str, stored_hash: str, salt: str) -> tuple[bool, bool]:
    """(password valida, hash da riscrivere).

    Il secondo valore e' True quando l'hash e' nello schema precedente o in
    un Argon2 con parametri ormai deboli: chi ha appena dimostrato di
    conoscere la password e' l'unico momento in cui si puo' ricalcolarla.
    """
    if _is_argon2(stored_hash):
        try:
            _argon2.verify(stored_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False, False
        return True, _argon2.check_needs_rehash(stored_hash)
    if not salt or not stored_hash:
        return False, False
    valid = hmac.compare_digest(_hash_password(password, salt), stored_hash)
    return valid, valid


def user_record_exists(users_file: str, username: str) -> bool:
    """Sola lettura: c'e' una voce per questo utente? Serve al login per
    decidere se il bootstrap dell'amministratore e' ancora da fare, senza
    scrivere niente a ogni tentativo fallito."""
    if not os.path.exists(users_file):
        return False
    try:
        data = _load_users(users_file)
    except Exception:
        return False
    return any(u.get("username") == username for u in data.get("users", []))


def ensure_default_admin(users_file: str, username: str, password: str) -> None:
    """Se ADMIN_PASSWORD è impostata, garantisce che esista l'utente admin con password aggiornata."""
    if not password:
        return

    with _users_lock, _get_users_lock(users_file):
        data = _load_users(users_file)
        user = next((u for u in data["users"] if u.get("username") == username), None)
        if user is None:
            data["users"].append(
                {
                    "username": username,
                    "role": "admin",
                    "active": True,
                    "salt": "",
                    "password_hash": _new_password_hash(password),
                    "created_at": datetime.now(UTC).isoformat(),
                }
            )
            _save_users(users_file, data)
        else:
            valid, rehash = _verify_password(password, user.get("password_hash", ""), user.get("salt", ""))
            if not valid or rehash:
                user["salt"] = ""
                user["password_hash"] = _new_password_hash(password)
                user["role"] = "admin"
                user["active"] = True
                user["updated_at"] = datetime.now(UTC).isoformat()
                _save_users(users_file, data)


def authenticate_user(users_file: str, username: str, password: str) -> dict | None:
    """Autentica utente con timing-safe comparison."""
    with _users_lock, _get_users_lock(users_file):
        data = _load_users(users_file)
        user = next((u for u in data["users"] if u.get("username") == username), None)

        # SECURITY: Timing-safe password check anche quando user non trovato
        # Usa un salt casuale per ogni tentativo per evitare timing e user enumeration
        if not user:
            with contextlib.suppress(VerifyMismatchError, VerificationError, InvalidHashError):
                _argon2.verify(_DUMMY_ARGON2_HASH, password)  # tempo comparabile a un utente esistente
            return None

        if not user.get("active", True):
            return None

        valid, rehash = _verify_password(password, user.get("password_hash", ""), user.get("salt", ""))
        if not valid:
            return None
        if rehash:
            # Migrazione trasparente dallo schema precedente: avviene qui,
            # l'unico momento in cui la password in chiaro e' disponibile.
            user["salt"] = ""
            user["password_hash"] = _new_password_hash(password)
            user["updated_at"] = datetime.now(UTC).isoformat()
            _save_users(users_file, data)
        return {"username": user["username"], "role": user.get("role", "viewer")}


def validate_admin_user(admin_user: dict | None) -> bool:
    """
    Valida che l'utente admin in session state sia valido e attivo.

    Args:
        admin_user: Dizionario utente da session state

    Returns:
        True se valido e attivo, False altrimenti
    """
    if admin_user is None:
        return False

    # Verifica struttura
    if not isinstance(admin_user, dict):
        return False

    username = admin_user.get("username")
    role = admin_user.get("role")

    if not username or not isinstance(username, str):
        return False

    if not role or not isinstance(role, str):
        return False

    # Verifica che sia admin
    return role == "admin"


def validate_password_strength(password: str) -> tuple[bool, str]:
    """
    Valida la forza della password secondo requisiti di sicurezza.

    Requisiti:
    - Almeno 8 caratteri
    - Almeno una lettera maiuscola
    - Almeno una lettera minuscola
    - Almeno un numero
    - Almeno un carattere speciale

    Args:
        password: Password da validare

    Returns:
        (valida, messaggio_errore)
    """
    if not password:
        return False, "La password non può essere vuota"

    if len(password) < 8:
        return False, "La password deve avere almeno 8 caratteri"

    if not any(c.isupper() for c in password):
        return False, "La password deve contenere almeno una lettera maiuscola"

    if not any(c.islower() for c in password):
        return False, "La password deve contenere almeno una lettera minuscola"

    if not any(c.isdigit() for c in password):
        return False, "La password deve contenere almeno un numero"

    special_chars = "!@#$%^&*()_+-=[]{}|;:,.<>?"
    if not any(c in special_chars for c in password):
        return False, "La password deve contenere almeno un carattere speciale"

    return True, ""


PASSWORD_LINK_HOURS = 72


def _drop_password_link(user: dict) -> None:
    user.pop("password_link_hash", None)
    user.pop("password_link_expires", None)


def _user_for_password_link(data: dict, token: str) -> dict | None:
    """L'account attivo a cui appartiene il link, se il link e' ancora valido."""
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    for user in data["users"]:
        if not hmac.compare_digest(str(user.get("password_link_hash", "")), digest):
            continue
        try:
            expires = datetime.fromisoformat(str(user.get("password_link_expires", "")))
        except ValueError:
            return None
        return user if user.get("active", True) and expires > datetime.now(UTC) else None
    return None


def create_password_link(users_file: str, username: str) -> tuple[str, str] | None:
    """(codice, scadenza) con cui la persona si sceglie la password da sola.

    Si salva solo l'impronta del codice: chi legge il file degli utenti o un
    backup non puo' usarlo. Un link nuovo annulla il precedente. None se
    l'account non esiste o e' disattivato.
    """
    with _users_lock, _get_users_lock(users_file):
        data = _load_users(users_file)
        user = next((u for u in data["users"] if u.get("username") == username), None)
        if user is None or not user.get("active", True):
            return None
        token = secrets.token_urlsafe(32)
        expires = (datetime.now(UTC) + timedelta(hours=PASSWORD_LINK_HOURS)).isoformat()
        user["password_link_hash"] = hashlib.sha256(token.encode("utf-8")).hexdigest()
        user["password_link_expires"] = expires
        _save_users(users_file, data)
        return token, expires


def password_link_username(users_file: str, token: str) -> str | None:
    """Di chi e' il link, senza consumarlo. None se non vale."""
    user = _user_for_password_link(_load_users(users_file), token)
    return str(user["username"]) if user else None


def use_password_link(users_file: str, token: str, password: str) -> str | None:
    """Imposta la password e consuma il link, in un solo passo sotto lock."""
    with _users_lock, _get_users_lock(users_file):
        data = _load_users(users_file)
        user = _user_for_password_link(data, token)
        if user is None:
            return None
        user["salt"] = ""
        user["password_hash"] = _new_password_hash(password)
        user["updated_at"] = datetime.now(UTC).isoformat()
        _drop_password_link(user)
        _save_users(users_file, data)
        return str(user["username"])


def create_or_update_user(
    users_file: str,
    username: str,
    role: str,
    password: str,
    active: bool = True,
) -> None:
    with _users_lock, _get_users_lock(users_file):
        data = _load_users(users_file)
        user = next((u for u in data["users"] if u.get("username") == username), None)
        if user is None:
            user_entry: dict[str, Any] = {
                "username": username,
                "created_at": datetime.now(UTC).isoformat(),
            }
            user = user_entry
            data["users"].append(user)

        user["role"] = role
        user["active"] = active
        if password:
            # Il campo `salt` resta per gli hash precedenti; Argon2 porta il
            # proprio salt dentro la stringa PHC.
            user["salt"] = ""
            user["password_hash"] = _new_password_hash(password)
        else:
            user.setdefault("salt", "")
        if password or not active:
            # Password decisa altrove o accesso spento: il link in giro non vale piu'.
            _drop_password_link(user)
        user["updated_at"] = datetime.now(UTC).isoformat()
        _save_users(users_file, data)


# ============================================================
# Mapping gruppi OIDC -> ruoli biblioteca (SSO -> ACL)
# ============================================================
# Persistito in data/oidc_group_mappings.json. Struttura:
#   {"mappings": [{"group": "hr-team", "library_id": "lib_x", "role": "viewer"}, ...]}
# I gruppi possono solo concedere viewer/editor, mai admin: l'elevazione a
# admin deve restare un'azione umana esplicita (principio di minor privilegio).

_OIDC_MAPPINGS_LOCK = threading.Lock()


def _oidc_mappings_path() -> str:
    from config import cfg

    data_dir = Path(getattr(cfg, "BASE_DIR", ".")) / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return str(data_dir / "oidc_group_mappings.json")


def load_oidc_group_mappings() -> list[dict]:
    path = _oidc_mappings_path()
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return []
    except Exception as error:
        _logger.warning("Impossibile leggere %s: %s", path, error)
        return []
    mappings = data.get("mappings")
    return mappings if isinstance(mappings, list) else []


def set_oidc_group_mapping(group: str, library_id: str, role: str) -> dict:
    """Aggiunge o aggiorna un mapping gruppo->biblioteca. Valida che la
    biblioteca esista; l'idempotenza è completa (upsert per chiave)."""
    if role not in {"viewer", "editor"}:
        raise ValueError("Il ruolo da gruppo SSO può essere solo viewer o editor")
    path = _oidc_mappings_path()
    with _OIDC_MAPPINGS_LOCK, _get_file_lock(path + ".lock"):
        mappings = load_oidc_group_mappings()
        entry = {"group": group, "library_id": library_id, "role": role}
        mappings = [m for m in mappings if not (m.get("group") == group and m.get("library_id") == library_id)]
        mappings.append(entry)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"mappings": mappings}, handle, indent=2, ensure_ascii=False)
    return entry


def remove_oidc_group_mapping(group: str, library_id: str) -> bool:
    path = _oidc_mappings_path()
    with _OIDC_MAPPINGS_LOCK, _get_file_lock(path + ".lock"):
        mappings = load_oidc_group_mappings()
        kept = [m for m in mappings if not (m.get("group") == group and m.get("library_id") == library_id)]
        if len(kept) == len(mappings):
            return False
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"mappings": kept}, handle, indent=2, ensure_ascii=False)
    return True


def resolve_oidc_group_role(groups: list[str] | None, library_id: str) -> str | None:
    """Ruolo concesso dai gruppi OIDC dell'utente su una biblioteca.

    Se più gruppi mappano sulla stessa biblioteca vince il privilegio più
    alto (editor > viewer). Nessun gruppo -> None.
    """
    if not groups:
        return None
    group_set = set(groups)
    roles = [
        m.get("role")
        for m in load_oidc_group_mappings()
        if m.get("library_id") == library_id and m.get("group") in group_set
    ]
    if "editor" in roles:
        return "editor"
    if "viewer" in roles:
        return "viewer"
    return None


def oidc_group_roles_for_user(groups: list[str] | None) -> dict[str, str]:
    """Mappa {library_id: ruolo_effettivo} per tutti i gruppi dell'utente.

    Usato dal listing biblioteche per la scoperta via SSO: una biblioteca
    raggiungibile solo via gruppo appare nell'elenco senza membership diretta.
    """
    if not groups:
        return {}
    group_set = set(groups)
    effective: dict[str, str] = {}
    for mapping in load_oidc_group_mappings():
        if mapping.get("group") not in group_set:
            continue
        library_id = mapping.get("library_id")
        role = mapping.get("role")
        if not library_id or role not in {"viewer", "editor"}:
            continue
        if effective.get(library_id) != "editor":
            effective[library_id] = role
    return effective


def list_users(users_file: str) -> list[dict]:
    data = _load_users(users_file)
    out = []
    for u in data["users"]:
        out.append(
            {
                "username": u.get("username", ""),
                "role": u.get("role", "viewer"),
                "active": bool(u.get("active", True)),
            }
        )
    return sorted(out, key=lambda x: x["username"].lower())


def delete_user(users_file: str, username: str) -> bool:
    """Rimuove l'account locale. True se esisteva.

    Non esisteva una cancellazione: gli account si potevano solo disattivare
    (`active: false`), che per il diritto alla cancellazione non basta — il
    record con nome utente e hash della password restava sul disco.
    """
    with _users_lock, _get_users_lock(users_file):
        data = _load_users(users_file)
        prima = len(data["users"])
        data["users"] = [u for u in data["users"] if u.get("username") != username]
        if len(data["users"]) == prima:
            return False
        _save_users(users_file, data)
        return True


def audit_entries_for(audit_file: str, actor: str) -> list[dict]:
    """Le voci di audit in cui `actor` e' l'autore.

    Servono al diritto di accesso. NON si cancellano con l'account: il log di
    audit e' un registro di sicurezza conservato per obbligo, ogni voce e'
    firmata e la firma copre il campo actor — pseudonimizzarlo invaliderebbe
    la firma, cioe' renderebbe la voce indistinguibile da una manomessa. E'
    l'eccezione prevista dall'art. 17(3)(b) e va dichiarata a chi chiede la
    cancellazione, non taciuta.
    """
    if not os.path.exists(audit_file):
        return []
    voci: list[dict] = []
    with open(audit_file, encoding="utf-8") as f:
        for riga in f:
            riga = riga.strip()
            if not riga:
                continue
            try:
                voce = json.loads(riga)
            except json.JSONDecodeError:
                continue
            if voce.get("actor") == actor:
                voci.append(voce)
    return voci


_remote_audit_queue: queue.Queue[dict[str, Any] | None] = queue.Queue(maxsize=10000)
_remote_audit_worker_started = False
_remote_audit_worker_lock = threading.Lock()


def _send_syslog_audit(entry: dict[str, Any], host: str, port: int, facility_name: str) -> None:
    """Inoltra una voce di audit a un collettore Syslog in formato RFC 5424, via UDP."""
    facility_map = {
        "kern": 0,
        "user": 1,
        "mail": 2,
        "daemon": 3,
        "auth": 4,
        "syslog": 5,
        "lpr": 6,
        "news": 7,
        "uucp": 8,
        "cron": 9,
        "authpriv": 10,
        "ftp": 11,
        "local0": 16,
        "local1": 17,
        "local2": 18,
        "local3": 19,
        "local4": 20,
        "local5": 21,
        "local6": 22,
        "local7": 23,
    }
    fac = facility_map.get(facility_name.lower(), 16)
    pri = (fac * 8) + 6  # 6 = Informational
    timestamp = entry.get("ts", datetime.now(UTC).isoformat())
    hostname = socket.gethostname()
    msg_payload = json.dumps(entry, ensure_ascii=False)
    rfc5424_msg = f"<{pri}>1 {timestamp} {hostname} ermes-knowledge - - - {msg_payload}\n"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(2.0)
        s.sendto(rfc5424_msg.encode("utf-8"), (host, port))


def _send_http_audit(entry: dict[str, Any], url: str, token: str) -> None:
    """Inoltra una voce di audit a un endpoint HTTPS SIEM, firmata Bearer se un token e' configurato."""
    import httpx

    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with httpx.Client(timeout=5.0) as client:
        resp = client.post(url, json=entry, headers=headers)
        resp.raise_for_status()


def _remote_audit_worker_loop() -> None:
    from config import cfg

    while True:
        try:
            entry = _remote_audit_queue.get()
            if entry is None:
                _remote_audit_queue.task_done()
                break

            if cfg.AUDIT_REMOTE_URL:
                try:
                    _send_http_audit(entry, cfg.AUDIT_REMOTE_URL, cfg.AUDIT_REMOTE_TOKEN)
                except Exception as ex:
                    _logger.warning("Errore invio audit log a SIEM Webhook (%s): %s", cfg.AUDIT_REMOTE_URL, ex)

            if cfg.AUDIT_SYSLOG_HOST:
                try:
                    _send_syslog_audit(
                        entry,
                        cfg.AUDIT_SYSLOG_HOST,
                        cfg.AUDIT_SYSLOG_PORT,
                        cfg.AUDIT_SYSLOG_FACILITY,
                    )
                except Exception as ex:
                    _logger.warning(
                        "Errore invio audit log a Syslog (%s:%s): %s",
                        cfg.AUDIT_SYSLOG_HOST,
                        cfg.AUDIT_SYSLOG_PORT,
                        ex,
                    )

            _remote_audit_queue.task_done()
        except Exception as exc:
            _logger.error("Errore imprevisto nel worker di audit remoto: %s", exc)


def _ensure_remote_audit_worker() -> None:
    global _remote_audit_worker_started
    if not _remote_audit_worker_started:
        with _remote_audit_worker_lock:
            if not _remote_audit_worker_started:
                worker = threading.Thread(
                    target=_remote_audit_worker_loop,
                    name="ermes-remote-audit-worker",
                    daemon=True,
                )
                worker.start()
                _remote_audit_worker_started = True


def _dispatch_remote_audit(entry: dict[str, Any]) -> None:
    """Mette in coda una voce per lo streaming SIEM, senza bloccare il chiamante.

    Il thread worker parte alla prima voce e resta in vita per il processo: lo
    streaming remoto non deve rallentare la scrittura locale, che resta la
    fonte di verita' (append_audit ha gia' scritto su disco quando questa
    funzione viene chiamata).
    """
    from config import cfg

    if not cfg.AUDIT_REMOTE_URL and not cfg.AUDIT_SYSLOG_HOST:
        return
    _ensure_remote_audit_worker()
    try:
        _remote_audit_queue.put_nowait(entry)
    except queue.Full:
        _logger.warning("Coda audit remoto piena: voce scartata per proteggere la latenza di sistema")


def flush_remote_audit(timeout: float = 5.0) -> None:
    """Attende lo svuotamento della coda di audit remoto (utile per test o graceful shutdown)."""
    with contextlib.suppress(Exception):
        _remote_audit_queue.join()


def append_audit(audit_file: str, action: str, actor: str, detail: dict | None = None) -> None:
    """Aggiunge una voce di audit con hash chaining crittografico (SHA-256) e firma HMAC."""
    from core.audit_chain import AuditChainManager

    record = AuditChainManager.append_record(audit_file=audit_file, action=action, actor=actor, detail=detail)

    # SIEM / streaming remoto del log di audit, fuori dal percorso critico.
    _dispatch_remote_audit(record)


def verify_audit_log_integrity(audit_file: str) -> tuple[int, int]:
    """Verifica l'integrità crittografica dell'intera catena di audit log.

    Returns:
        (total_entries, valid_entries)
    """
    from core.audit_chain import AuditChainManager

    res = AuditChainManager.verify_chain(audit_file)
    return res["total_entries"], res["verified_entries"]
