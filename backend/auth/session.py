"""Validate short-lived Better Auth API tokens against its cached public keys."""
import os
from functools import lru_cache
from typing import Any

import jwt
from jwt import PyJWKClient
from sqlalchemy import text
from backend.models.database import session_scope


class AuthError(Exception):
    pass


def auth_mode():
    return 'demo' if os.getenv('AUTH_MODE', 'better-auth').lower() == 'demo' else 'better-auth'


def auth_config():
    return {'authMode': auth_mode(), 'url': '/auth',
            'emailEnabled': os.getenv('AUTH_EMAIL_ENABLED', 'false').lower() == 'true'}


def demo_user() -> dict[str, Any]:
    return {'email': 'demo@droplet.local', 'name': 'Droplet Demo', 'subject': 'demo-user'}


@lru_cache(maxsize=1)
def jwks_client():
    return PyJWKClient(os.getenv('AUTH_JWKS_URL', 'http://127.0.0.1:13000/auth/jwks'), timeout=5)


def validate_access_token(token):
    try:
        key = jwks_client().get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token, key.key, algorithms=['EdDSA'],
            issuer=os.getenv('AUTH_ISSUER', 'http://localhost:5173/auth'), audience='droplet-api',
            options={'require': ['exp', 'iat', 'sub', 'iss', 'aud', 'sid']},
        )
        subject = payload['sub']
        if not isinstance(subject, str) or not 0 < len(subject) <= 160:
            raise AuthError('Invalid token subject')
    except jwt.PyJWTError as exc:
        raise AuthError('Invalid access token') from exc
    with session_scope() as session:
        active = session.scalar(text("""
            SELECT EXISTS (SELECT FROM auth_sessions s JOIN auth_users u ON u.id=s."userId"
                WHERE s.id=:session AND u.id=:subject AND s."expiresAt">now()
                  AND (NOT coalesce(u.banned,false) OR u."banExpires"<now()))
        """), {'session': payload['sid'], 'subject': subject})
    if not active:
        raise AuthError('Session revoked or account disabled')
    return {'email': payload.get('email'), 'name': payload.get('name') or 'Droplet user', 'subject': subject}
