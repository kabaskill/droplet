"""Emit the public API contract for TypeScript generation without starting a server."""

import json

from fastapi import FastAPI

from backend.api.platform_routes import platform_router

app = FastAPI(title="Droplet Environmental Data", version="1.0.0")
app.include_router(platform_router)
print(json.dumps(app.openapi()))
