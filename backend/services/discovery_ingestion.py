"""Worker-only national station catalogue and bounded weather acquisition."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
import json
import requests
from sqlalchemy import text
from backend.models.database import engine, session_scope
from backend.repositories.environment import record_revision, invalidate, write_lock
from backend.repositories.weather_expansion import record_scalar
from backend.services import environmental_sources as src
from backend.services.water_sources import (
    parse_water_station,
    parse_rainfall_product,
    SOURCE_ERRORS,
)
from backend.services.weather_expansion import parse_discharge, parse_temperature
from backend.services.environment_ingestion import product_lock


def upsert_station(session, station):
    session.execute(
        text(
            """INSERT INTO discovery_stations(id,name,source,river,geom,products,checked_at)
      VALUES(:id,:name,:source,:river,ST_SetSRID(ST_MakePoint(:lon,:lat),4326),CAST(:products AS jsonb),:now)
      ON CONFLICT(id) DO UPDATE SET name=excluded.name,river=excluded.river,geom=excluded.geom,
      products=excluded.products,checked_at=excluded.checked_at,active=true"""
        ),
        station,
    )


def refresh_catalog():
    from backend.models.geography import migrate_geography

    migrate_geography(engine)
    now = datetime.now(UTC)
    counts = {"gauges": 0, "weather": 0, "rejected": 0}
    with product_lock(engine, "water") as acquired:
        if not acquired:
            return {"status": "already_running"}
        with requests.Session() as http:
            r = http.get(
                src.PEGELONLINE_URL,
                params={
                    "includeTimeseries": "true",
                    "includeCurrentMeasurement": "true",
                    "includeCharacteristicValues": "true",
                },
                timeout=30,
            )
            r.raise_for_status()
            stations = r.json()
            if not isinstance(stations, list) or len(stations) < 100:
                raise ValueError("incomplete_catalogue")
            with session_scope() as session:
                write_lock(session)
                for station in stations:
                    try:
                        row = parse_water_station("catalogue", station, now)
                    except SOURCE_ERRORS:
                        counts["rejected"] += 1
                        continue
                    record_revision(
                        session,
                        "water",
                        SimpleNamespace(**row),
                        evidence=row["_evidence"],
                        link_compatibility=False,
                    )
                    products = ["water"]
                    try:
                        q = parse_discharge("catalogue", station, now)
                        record_scalar(session, "discharge", q, None, now)
                        products.append("discharge")
                    except SOURCE_ERRORS:
                        pass
                    upsert_station(
                        session,
                        dict(
                            id="pegelonline:" + row["station_id"],
                            name=row["station_name"],
                            source="pegelonline",
                            river=row["water_body"],
                            lat=row["latitude"],
                            lon=row["longitude"],
                            products=json.dumps(products),
                            now=now,
                        ),
                    )
                    counts["gauges"] += 1
                session.execute(
                    text(
                        "UPDATE discovery_stations SET active=false WHERE source='pegelonline' AND NOT(id=ANY(:ids))"
                    ),
                    {
                        "ids": [
                            "pegelonline:" + str(s["uuid"])
                            for s in stations
                            if s.get("uuid")
                        ]
                    },
                )
                invalidate(session, families=("water", "discharge"))
            # Independent catalogue retrieval: a DWD failure cannot roll back valid gauges.
            weather = {}
            for kind in ("temperature", "precipitation"):
                src._DWD_STATION_CACHE.pop(kind, None)
                for station in src._dwd_station_index(http, kind, 15):
                    item = weather.setdefault(
                        station.station_id,
                        dict(
                            id="dwd:" + station.station_id,
                            name=station.name,
                            source="dwd",
                            river=None,
                            lat=station.latitude,
                            lon=station.longitude,
                            products=[],
                            now=now,
                        ),
                    )
                    item["products"].append(
                        "temperature" if kind == "temperature" else "rainfall"
                    )
            if len(weather) < 100:
                raise ValueError("incomplete_weather_catalogue")
            with session_scope() as session:
                write_lock(session)
                for item in weather.values():
                    item["products"] = json.dumps(item["products"])
                    upsert_station(session, item)
                session.execute(
                    text(
                        "UPDATE discovery_stations SET active=false WHERE source='dwd' AND checked_at<:now"
                    ),
                    {"now": now},
                )
                invalidate(session)
            counts["weather"] = len(weather)
    return counts


def refresh_weather_station(station_id):
    if not station_id.startswith("dwd:"):
        return
    now = datetime.now(UTC)
    with session_scope() as session:
        if not session.scalar(
            text("SELECT pg_try_advisory_xact_lock(hashtextextended(:id,0))"),
            {"id": station_id},
        ):
            return
        row = (
            session.execute(
                text(
                    "SELECT *,ST_X(geom) AS lon,ST_Y(geom) AS lat FROM discovery_stations WHERE id=:id"
                ),
                {"id": station_id},
            )
            .mappings()
            .first()
        )
        if not row:
            return
        # Record the attempt before remote I/O, bounding repeated failures and duplicate jobs.
        last = session.scalar(
            text("SELECT attempted_at FROM discovery_weather_checks WHERE id=:id"),
            {"id": station_id},
        )
        if last and now - last < timedelta(hours=6):
            return
        session.execute(
            text(
                "INSERT INTO discovery_weather_checks(id,attempted_at,status) VALUES(:id,:now,'running') ON CONFLICT(id) DO UPDATE SET attempted_at=excluded.attempted_at,status='running'"
            ),
            {"id": station_id, "now": now},
        )
        row = dict(row)
    station = SimpleNamespace(
        station_id=station_id.split(":")[1],
        name=row["name"],
        latitude=row["lat"],
        longitude=row["lon"],
    )
    failures = []
    with requests.Session() as http:
        for family in row["products"]:
            try:
                temperature = family == "temperature"
                url = (
                    src.DWD_TEMPERATURE_PRODUCT_URL
                    if temperature
                    else src.DWD_PRECIPITATION_PRODUCT_URL
                ).format(station_id=station.station_id)
                raw = src._fetch_dwd_product_text(
                    http,
                    url,
                    "produkt_tu_stunde_" if temperature else "produkt_rr_stunde_",
                    15,
                )
                with session_scope() as session:
                    write_lock(session)
                    if temperature:
                        for point in parse_temperature(raw, station, "catalogue", now):
                            record_scalar(session, "temperature", point, None, now)
                    else:
                        start, end, total = parse_rainfall_product(
                            raw, station.station_id, now
                        )
                        original = [
                            r
                            for r in src._read_dwd_rows(raw)
                            if (stamp := src._parse_dwd_timestamp(r.get("MESS_DATUM")))
                            and start < stamp <= end
                        ]
                        point = SimpleNamespace(
                            station_id=station.station_id,
                            station_name=station.name,
                            latitude=station.latitude,
                            longitude=station.longitude,
                            window_start=start,
                            window_end=end,
                            total_mm=total,
                            received_at=now,
                            source_url=url,
                        )
                        record_revision(
                            session,
                            "rainfall",
                            point,
                            evidence={
                                "quality": "provisional",
                                "flags": {
                                    "QN_8": sorted(
                                        {r.get("QN_8", "") for r in original}
                                    )
                                },
                                "original": original,
                                "basis": "source_record",
                            },
                            link_compatibility=False,
                        )
                    invalidate(session, families=(family,))
            except SOURCE_ERRORS:
                failures.append(family)
    with session_scope() as session:
        session.execute(
            text("UPDATE discovery_weather_checks SET status=:status WHERE id=:id"),
            {
                "id": station_id,
                "status": "failed:" + ",".join(failures) if failures else "succeeded",
            },
        )
    return {"id": station_id, "failures": failures}


def enqueue_weather(session, place_id):
    # No network retrieval in requests. At most three nearest stations per topic, bounded to the expansion limit.
    from backend.tasks.water import refresh_discovery_weather

    rows = session.execute(
        text(
            """WITH candidates AS (SELECT s.id,s.products,ST_Distance(s.geom::geography,p.geom::geography) AS distance
      FROM discovery_stations s CROSS JOIN discovery_locations p WHERE p.id=:id AND s.source='dwd' AND s.active
      AND ST_DWithin(s.geom::geography,p.geom::geography,150000))
      SELECT DISTINCT id FROM (SELECT id,row_number() OVER(PARTITION BY product ORDER BY distance,id) AS rank
      FROM candidates CROSS JOIN LATERAL jsonb_array_elements_text(products) product) ranked WHERE rank<=3"""
        ),
        {"id": place_id},
    ).scalars()
    for station_id in rows:
        enqueue_station(station_id)


def enqueue_station(station_id):
    from backend.tasks.water import refresh_discovery_weather
    from backend.cache.environment import client
    from redis.exceptions import RedisError
    from kombu.exceptions import OperationalError

    if not station_id.startswith("dwd:"):
        return
    try:
        if client().set(
            "droplet:weather-request:" + station_id, "1", nx=True, ex=21600
        ):
            refresh_discovery_weather.delay(station_id)
    except (RedisError, OperationalError):
        try:
            client().delete("droplet:weather-request:" + station_id)
        except RedisError:
            pass
