import logging
import os
from time import perf_counter

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException

from backend.api.discovery_routes import discovery_router
from backend.api.routes import api_router
from backend.api.platform_routes import platform_router
from backend.api.water_routes import water_router
from backend.models.database import session_scope

logger = logging.getLogger("droplet.api")


class ResponseHeaders:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = perf_counter()

        async def respond(message):
            if message["type"] == "http.response.start":
                path = scope["path"]
                headers = MutableHeaders(scope=message)
                if path.startswith(("/api/water/places", "/api/auth/me")):
                    headers["Cache-Control"] = "private, no-store"
                    headers.add_vary_header("Authorization")
                elif path.startswith("/api/discovery") and not path.endswith(".pmtiles"):
                    headers["Cache-Control"] = "no-store"
                route = scope.get("route")
                logger.info("request method=%s route=%s status=%s duration_ms=%.1f", scope["method"],
                            getattr(route, "path", "unmatched"), message["status"],
                            (perf_counter() - started) * 1000)
            await send(message)

        await self.app(scope, receive, respond)


def create_app() -> FastAPI:
    app = FastAPI(title="Droplet Environmental Data", version="0.2.0",
                  description="Official German environmental measurements, with station identity and provenance.",
                  docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.add_middleware(ResponseHeaders)
    origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "PUT", "DELETE"],
                       allow_headers=["Authorization", "Content-Type", "Range"])

    @app.exception_handler(HTTPException)
    async def http_error(_request, exc):
        detail = exc.detail if isinstance(exc.detail, dict) else {"code": "http_error", "error": exc.detail}
        return JSONResponse(detail, status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        saved_place = request.url.path.startswith("/api/water/places/")
        issues = [{"field": ".".join(map(str, error["loc"])), "message": error["msg"]}
                  for error in exc.errors()]
        return JSONResponse({"code": "invalid_place_request" if saved_place else "invalid_request",
                             "error": "Request validation failed", "issues": issues},
                            status_code=400 if saved_place else 422)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(_request, exc):
        logger.error("database_request_failed type=%s", type(exc).__name__)
        return JSONResponse({"code": "database_unavailable", "error": "Data is temporarily unavailable"},
                            status_code=503)

    @app.get("/healthz", tags=["Operations"])
    def healthz():
        return {"status": "ok", "service": "droplet-backend"}

    @app.get("/readyz", tags=["Operations"])
    def readyz():
        with session_scope() as session:
            session.execute(text("SELECT PostGIS_Version(), (SELECT backfill FROM synchronization_windows LIMIT 1), (SELECT observation_generation FROM discovery_stations LIMIT 1), (SELECT visits FROM city_visit_days LIMIT 1)"))
        return {"status": "ready"}

    app.include_router(api_router)
    app.include_router(platform_router)
    app.include_router(water_router)
    app.include_router(discovery_router)
    return app
