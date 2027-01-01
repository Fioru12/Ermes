"""
api/users.py
User management (admin) — RBAC.
"""

import logging
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from api.auth import _invalidate_sessions_for_user, _require_role, rate_limited
from config import cfg
from core.rate_limiter import get_rate_limiter

_logger = logging.getLogger(__name__)

router = APIRouter(tags=["RBAC"])


class ApiKeyResponse(BaseModel):
    success: bool
    api_key: str | None = None
    username: str
    role: str
    message: str = ""


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=50, description="Nome utente")
    role: str = Field(default="viewer", description="Ruolo: admin, editor, viewer")


class CreateLocalAccountRequest(CreateUserRequest):
    password: str | None = Field(
        default=None,
        min_length=8,
        max_length=256,
        description="Password iniziale. Senza, la risposta contiene un link con cui la persona se la sceglie.",
    )


class UsePasswordLinkRequest(BaseModel):
    token: str = Field(..., min_length=20, max_length=200)
    # Senza password si chiede solo di chi e' il link.
    password: str | None = Field(default=None, max_length=256)


class UpdateLocalAccountRequest(BaseModel):
    role: str | None = Field(default=None, description="Nuovo ruolo: admin, editor, viewer")
    password: str | None = Field(default=None, min_length=8, max_length=256, description="Nuova password")
    active: bool | None = Field(default=None, description="Abilita o disabilita l'accesso web")


def _validated_username_and_role(username_value: str, role_value: str) -> tuple[str, str]:
    from core.input_validator import sanitize_username

    username = sanitize_username(username_value.strip().lower())
    if not username or len(username) < 2:
        raise HTTPException(400, "Nome utente non valido (min 2 caratteri alfanumerici)")
    role = role_value.strip().lower()
    if role not in {"admin", "editor", "viewer"}:
        raise HTTPException(400, f"Ruolo non valido: {role}")
    return username, role


@router.get("/api/accounts", summary="Elenco account web locali")
async def list_local_accounts(user: dict = Depends(_require_role("admin"))):
    """List password-based local accounts without exposing authentication data."""
    from core.governance import list_users

    return {"users": list_users(cfg.USERS_FILE)}


@router.post("/api/accounts", summary="Crea un account web locale", dependencies=[Depends(rate_limited)])
async def create_local_account(req: CreateLocalAccountRequest, user: dict = Depends(_require_role("admin"))):
    """Create a local browser-login account; password is never returned or logged."""
    from core.governance import append_audit, create_or_update_user, list_users, validate_password_strength

    username, role = _validated_username_and_role(req.username, req.role)
    if any(item.get("username") == username for item in list_users(cfg.USERS_FILE)):
        raise HTTPException(409, "Esiste gia un account con questo nome utente")
    if req.password is not None:
        valid, reason = validate_password_strength(req.password)
        if not valid:
            raise HTTPException(422, reason)
    # Senza password se ne mette una casuale che nessuno conosce: l'account
    # esiste, ma ci si entra solo dopo aver usato il link.
    create_or_update_user(cfg.USERS_FILE, username, role, req.password or secrets.token_urlsafe(32), active=True)
    append_audit(
        cfg.AUDIT_FILE, "local_account_created", user.get("username", "admin"), {"username": username, "role": role}
    )
    result = {"success": True, "username": username, "role": role, "message": "Account locale creato"}
    if req.password is None:
        result |= _new_password_link(username, user)
    return result


def _new_password_link(username: str, actor: dict) -> dict:
    from core.governance import append_audit, create_password_link

    link = create_password_link(cfg.USERS_FILE, username)
    if link is None:
        raise HTTPException(404, "Account locale non trovato o disattivato")
    # Il codice non va nel registro: chi lo legge potrebbe usarlo.
    append_audit(cfg.AUDIT_FILE, "password_link_created", actor.get("username", "admin"), {"username": username})
    result = {"password_link_token": link[0], "password_link_expires": link[1]}
    public_url = getattr(cfg, "PUBLIC_URL", "")
    return result | ({"password_link_base": public_url} if public_url else {})


@router.post(
    "/api/accounts/{username}/password-link",
    summary="Prepara un link monouso per scegliere la password",
    dependencies=[Depends(rate_limited)],
)
async def create_account_password_link(username: str, user: dict = Depends(_require_role("admin"))):
    """Per chi e' nuovo o ha dimenticato la password. La password attuale vale finche' il link non e' usato."""
    from core.input_validator import sanitize_username

    username = sanitize_username(username.strip().lower())
    if username == cfg.ADMIN_USERNAME.strip().lower():
        raise HTTPException(400, "L'account amministratore iniziale si modifica solo tramite la configurazione locale")
    return {"username": username} | _new_password_link(username, user)


@router.post("/api/auth/password-link", include_in_schema=False)
def use_account_password_link(req: UsePasswordLinkRequest, http_request: Request):
    """Senza accesso: chi ha il link vede di chi e', e sceglie la password una volta sola."""
    from core.governance import (
        append_audit,
        password_link_username,
        use_password_link,
        validate_password_strength,
    )

    client_ip = http_request.client.host if http_request.client else "unknown"
    allowed, reason = get_rate_limiter().check_request_rate(f"password-link:{client_ip}", max_per_minute=60)
    if not allowed:
        raise HTTPException(429, reason)
    invalid = HTTPException(410, "Questo link non vale più: è scaduto o è già stato usato. Chiedine uno nuovo.")
    username = password_link_username(cfg.USERS_FILE, req.token)
    if username is None:
        raise invalid
    if req.password is None:
        return {"username": username}
    valid, reason = validate_password_strength(req.password)
    if not valid:
        raise HTTPException(422, reason)
    username = use_password_link(cfg.USERS_FILE, req.token, req.password)
    if username is None:
        raise invalid
    # Se la password era stata rubata, chi era dentro esce.
    _invalidate_sessions_for_user(username)
    append_audit(cfg.AUDIT_FILE, "password_link_used", username, {"username": username})
    return {"success": True, "username": username}


@router.patch("/api/accounts/{username}", summary="Aggiorna un account web locale")
async def update_local_account(
    username: str, req: UpdateLocalAccountRequest, user: dict = Depends(_require_role("admin"))
):
    """Change role, password or active state without ever returning credentials."""
    from core.governance import append_audit, create_or_update_user, list_users, validate_password_strength
    from core.input_validator import sanitize_username

    username = sanitize_username(username.strip().lower())
    existing_accounts = list_users(cfg.USERS_FILE)
    existing = next((item for item in existing_accounts if item.get("username") == username), None)
    if existing is None:
        raise HTTPException(404, "Account locale non trovato")
    if req.role is None and req.password is None and req.active is None:
        raise HTTPException(400, "Nessuna modifica richiesta")

    role = existing.get("role", "viewer") if req.role is None else req.role.strip().lower()
    if role not in {"admin", "editor", "viewer"}:
        raise HTTPException(400, f"Ruolo non valido: {role}")
    active = bool(existing.get("active", True)) if req.active is None else bool(req.active)
    actor_username = user.get("username", "")
    bootstrap_username = cfg.ADMIN_USERNAME.strip().lower()
    if username == bootstrap_username and (not active or role != "admin" or req.password is not None):
        raise HTTPException(400, "L'account amministratore iniziale si modifica solo tramite la configurazione locale")
    if username == actor_username and (not active or role != "admin"):
        raise HTTPException(400, "Non puoi disattivare o ridurre il tuo stesso account amministratore")
    if req.password is not None:
        valid, reason = validate_password_strength(req.password)
        if not valid:
            raise HTTPException(422, reason)

    # Always retain at least one active administrator, avoiding local lockout.
    active_admins = sum(
        1
        for account in existing_accounts
        if account.get("username") != username and account.get("role") == "admin" and account.get("active", True)
    )
    if role == "admin" and active:
        active_admins += 1
    if active_admins < 1:
        raise HTTPException(400, "Deve rimanere almeno un amministratore attivo")

    create_or_update_user(cfg.USERS_FILE, username, role, req.password or "", active=active)
    _invalidate_sessions_for_user(username)
    append_audit(
        cfg.AUDIT_FILE,
        "local_account_updated",
        actor_username or "admin",
        {"username": username, "role": role, "active": active, "password_changed": req.password is not None},
    )
    return {
        "success": True,
        "username": username,
        "role": role,
        "active": active,
        "message": "Account locale aggiornato",
    }


@router.get("/api/users", summary="Elenco utenti con API key")
async def list_api_users(user: dict = Depends(_require_role("admin"))):
    from core.governance import list_api_keys

    return {"users": list_api_keys()}


@router.post("/api/users", summary="Crea un nuovo utente con API key", dependencies=[Depends(rate_limited)])
async def create_api_user(req: CreateUserRequest, user: dict = Depends(_require_role("admin"))):
    from core.governance import set_user_api_key

    username, role = _validated_username_and_role(req.username, req.role)

    api_key = set_user_api_key(username, role=role)
    from core.governance import append_audit

    append_audit(
        cfg.AUDIT_FILE, "user_api_key_created", user.get("username", "admin"), {"username": username, "role": role}
    )

    return ApiKeyResponse(
        success=True,
        api_key=api_key,
        username=username,
        role=role,
        message="API key creata. SALVALA: non sarà più mostrata.",
    )


@router.post(
    "/api/users/{username}/rotate-key", summary="Rigenera la API key di un utente", dependencies=[Depends(rate_limited)]
)
async def rotate_api_key(username: str, user: dict = Depends(_require_role("admin"))):
    from core.governance import list_api_keys, revoke_user_api_key, set_user_api_key

    username = username.strip().lower()
    existing_user = next((item for item in list_api_keys() if item.get("username") == username), None)
    if existing_user is None:
        raise HTTPException(404, f"Utente '{username}' non trovato")
    if not revoke_user_api_key(username):
        raise HTTPException(404, f"Utente '{username}' non trovato")

    # Rotation changes the secret only; it must never silently change access.
    role = existing_user.get("role", "viewer")
    new_key = set_user_api_key(username, role=role)
    from core.governance import append_audit

    append_audit(cfg.AUDIT_FILE, "user_api_key_rotated", user.get("username", "admin"), {"username": username})

    return {
        "success": True,
        "api_key": new_key,
        "username": username,
        "role": role,
        "message": "API key rigenerata. SALVALA: non sarà più mostrata.",
    }


@router.delete("/api/users/{username}", summary="Revoca la API key di un utente")
async def delete_api_user(username: str, user: dict = Depends(_require_role("admin"))):
    from core.governance import revoke_user_api_key

    username = username.strip().lower()
    if not revoke_user_api_key(username):
        raise HTTPException(404, f"Utente '{username}' non trovato")

    from core.governance import append_audit

    append_audit(cfg.AUDIT_FILE, "user_api_key_revoked", user.get("username", "admin"), {"username": username})

    return {"success": True, "message": f"API key di '{username}' revocata"}
