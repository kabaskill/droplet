import os
from functools import lru_cache
from typing import Any

import jwt
from jwt import PyJWKClient


class AuthError(Exception):
    pass


def auth_mode() -> str:
    mode = os.getenv("AUTH_MODE", "keycloak").lower()

    if mode not in {"demo", "keycloak"}:
        return "keycloak"

    return mode


def auth_config() -> dict[str, str | list[str]]:
    enabled = {alias.strip() for alias in os.getenv("KEYCLOAK_SOCIAL_PROVIDERS", "").split(",")}
    return {
        "authMode": auth_mode(),
        "providers": [name for name in ("google", "github") if name in enabled],
        "clientId": os.getenv("KEYCLOAK_CLIENT_ID", "droplet-frontend"),
        "realm": os.getenv("KEYCLOAK_REALM", "droplet"),
        "url": public_keycloak_url(),
    }


def demo_user() -> dict[str, Any]:
    return {
        "email": "demo@droplet.local",
        "name": "Droplet Demo",
        "subject": "demo-user",
    }


def internal_keycloak_url() -> str:
    return os.getenv("KEYCLOAK_URL", "http://localhost:8080").rstrip("/")


def public_keycloak_url() -> str:
    return os.getenv("KEYCLOAK_PUBLIC_URL", internal_keycloak_url()).rstrip("/")


@lru_cache(maxsize=1)
def jwks_client() -> PyJWKClient:
    realm = os.getenv("KEYCLOAK_REALM", "droplet")
    return PyJWKClient(
        f"{internal_keycloak_url()}/realms/{realm}/protocol/openid-connect/certs"
    )


def validate_access_token(token: str) -> dict[str, Any]:
    realm = os.getenv("KEYCLOAK_REALM", "droplet")
    client_id = os.getenv("KEYCLOAK_CLIENT_ID", "droplet-frontend")
    issuer = f"{public_keycloak_url()}/realms/{realm}"

    try:
        signing_key = jwks_client().get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=issuer,
            options={"verify_aud": False, "require": ["exp", "sub", "iss"]},
        )
        audience = payload.get("aud", [])
        if isinstance(audience, str):
            audience = [audience]
        # Browser tokens from Keycloak may list the account service as their
        # audience and identify this frontend through the authorized party.
        if not ((isinstance(audience, list) and client_id in audience) or payload.get("azp") == client_id):
            raise AuthError("Unexpected token audience")
        subject = payload["sub"]
        if not isinstance(subject, str) or not 0 < len(subject) <= 160:
            raise AuthError("Invalid token subject")
    except jwt.PyJWTError as exc:
        raise AuthError(str(exc)) from exc

    return {
        "email": payload.get("email"),
        "name": payload.get("name") or payload.get("preferred_username") or "Droplet user",
        "subject": payload.get("sub"),
    }
