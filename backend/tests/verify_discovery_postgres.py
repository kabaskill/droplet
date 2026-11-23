"""Opt-in verification on a checkpoint-5 snapshot clone, never the app database.

CHECKPOINT_RESTORE_DATABASE_URL must end in _restore. Test changes roll back.
"""

import os
import tempfile
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from backend.models.geography import migrate_geography
from backend.repositories.discovery import (
    search_places,
    location,
    station_rows,
    evaluate_stations,
    rank_stations,
)
from backend.services.place_import import import_places


def verify(engine):
    if engine.dialect.name != "postgresql" or not engine.url.database.endswith(
        "_restore"
    ):
        raise ValueError("Use an isolated restored PostgreSQL clone ending in _restore")

    def counts():
        with engine.connect() as conn:
            return [
                conn.scalar(text("SELECT count(*) FROM " + table))
                for table in (
                    "environment_evidence_revisions",
                    "saved_places",
                    "discovery_locations",
                    "discovery_areas",
                    "discovery_stations",
                )
            ]

    before = counts()
    migrate_geography(engine)
    migrate_geography(engine)
    assert counts() == before
    assert import_places(engine, ".local-data/checkpoint-5")["status"] == "unchanged"
    with tempfile.TemporaryDirectory() as directory:
        Path(directory, "GN250.csv").write_text("OBA;STAAT;VIRTUELL\n")
        Path(directory, "bkg-gem.json").write_text(
            '{"features":[],"crs":{"properties":{"name":"EPSG:4326"}}}'
        )
        try:
            import_places(engine, directory)
        except ValueError as error:
            assert str(error) == "incomplete_national_index"
        else:
            raise AssertionError("Incomplete release was accepted")
    assert counts() == before
    with Session(engine) as session:
        munich = search_places(session, "Muncen")[0]
        assert munich["name"] == "München" and munich["ags"] == "09162000"
        assert len({p["district"] for p in search_places(session, "Neustadt")}) > 1
        assert search_places(session, "%_") == []
        rows = evaluate_stations(station_rows(session, munich["id"]))
        result = rank_stations(rows, "temperature")
        assert not result["representative"]
        assert any(
            s["inArea"] and s["name"] == "München-Stadt" for s in result["stations"]
        )
        assert 48 < munich["latitude"] < 49 and 11 < munich["longitude"] < 12
        assert location(session, "missing") is None
        assert (
            session.scalar(
                text(
                    "SELECT count(*) FROM pg_indexes WHERE tablename LIKE 'discovery_%' AND indexdef LIKE '%USING gist%'"
                )
            ).__int__()
            >= 3
        )

    # Exercise the real protected saved-place routes with isolated mocked identities.
    from backend.api.app import create_app
    connection = engine.connect()
    transaction = connection.begin()

    @contextmanager
    def test_session():
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
            session.commit()

    try:
        with patch("backend.api.water_routes.session_scope", test_session), patch.dict(
            os.environ, {"AUTH_MODE": "keycloak"}
        ), patch(
            "backend.auth.dependencies.validate_access_token",
            return_value={"subject": "checkpoint5-test-a"},
        ) as token:
            client = TestClient(create_app())
            path = "/api/water/places/" + munich["id"]
            headers = {"Authorization": "Bearer test"}
            assert client.put(path, json={"isDefault": True}).status_code == 401
            assert (
                client.put(path, json={"isDefault": True}, headers=headers).status_code
                == 200
            )
            result = client.get("/api/water/places", headers=headers)
            assert any(
                r["regionId"] == munich["id"] and r["isDefault"] and r["name"] == munich["name"]
                and r["district"] == munich["district"] for r in result.json()
            )
            assert "no-store" in result.headers["Cache-Control"]
            token.return_value = {"subject": "checkpoint5-test-b"}
            assert client.get("/api/water/places", headers=headers).json() == []
            assert (
                client.put(
                    "/api/water/places/invalid", json={}, headers=headers
                ).status_code
                == 404
            )
    finally:
        transaction.rollback()
        connection.close()
    assert counts() == before
    print(
        "PostGIS migration/import idempotency, fuzzy search, boundaries, indexes, saved city/default/auth isolation passed; counts:",
        before,
    )


if __name__ == "__main__":
    verify(create_engine(os.environ["CHECKPOINT_RESTORE_DATABASE_URL"]))
