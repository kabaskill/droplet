from fastapi import HTTPException


def fail(status: int, code: str, message: str | None = None):
    raise HTTPException(status, {"code": code, **({"error": message} if message else {})})
