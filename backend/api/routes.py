"""Public identity configuration and the signed-in account."""

from fastapi import APIRouter
from pydantic import BaseModel

from backend.auth.dependencies import CurrentUser
from backend.auth.keycloak import auth_config as build_auth_config

api_router = APIRouter(prefix="/api")


class AuthConfig(BaseModel):
    authMode: str
    clientId: str
    providers: list[str]
    realm: str
    url: str


class Account(BaseModel):
    email: str | None = None
    name: str
    subject: str


@api_router.get("/auth/config", response_model=AuthConfig)
def auth_config():
    return build_auth_config()


@api_router.get("/auth/me", response_model=Account)
def auth_me(user: CurrentUser):
    return user
