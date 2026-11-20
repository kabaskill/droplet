from fastapi import HTTPException
from pydantic import BaseModel


class Issue(BaseModel):
    field: str
    message: str


class ApiError(BaseModel):
    code: str
    error: str | None = None
    issues: list[Issue] | None = None


def fail(status: int, code: str, message: str | None = None):
    raise HTTPException(status, {"code": code, **({"error": message} if message else {})})
