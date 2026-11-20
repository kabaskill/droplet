from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.api.errors import fail
from backend.auth.keycloak import AuthError, auth_mode, demo_user, validate_access_token


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
):
    if auth_mode() == "demo":
        return demo_user()
    if not credentials:
        fail(401, "unauthenticated", "Missing bearer token")
    try:
        return validate_access_token(credentials.credentials)
    except AuthError:
        fail(401, "unauthenticated", "Invalid bearer token")


CurrentUser = Annotated[dict, Depends(current_user)]
