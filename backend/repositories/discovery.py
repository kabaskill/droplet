"""Local geographic discovery. Selection ranks stations, never merges measurements."""

from datetime import UTC, datetime
from sqlalchemy import text
from backend.services.place_import import normalize
from backend.repositories.water import iso, freshness
from backend.repositories.environment import revision_metadata
from backend.repositories.weather_expansion import latest_points
from backend.models.environment import (
    GaugeRevision,
    RainRevision,
    TemperatureRevision,
    DischargeRevision,
)

LOCATION_FIELDS = 'id,name,aliases,municipality,district,state,ags,population,ST_X(geom) AS longitude,ST_Y(geom) AS latitude,release_id AS "releaseId",active'


def search_places(session, query):
    q = normalize(query.strip())
    if len(q) < 2:
        return []
    if len(q) > 100:
        raise ValueError("query_too_long")
    # Escape wildcard characters: user text is never a LIKE pattern.
    prefix = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    return [
        dict(r)
        for r in session.execute(
            text(f"""SELECT {LOCATION_FIELDS} FROM discovery_locations
        WHERE active AND (search_name LIKE :prefix OR search_name % :q OR :q <% search_name)
        ORDER BY (lower(name)=:raw) DESC,(search_name LIKE :prefix) DESC,
        similarity(:q,replace(translate(lower(name),'äöü','aou'),'ß','ss')) DESC,
        word_similarity(:q,search_name) DESC,population DESC,id LIMIT 12"""),
            {"q": q, "prefix": prefix, "raw": query.casefold()},
        ).mappings()
    ]


def location(session, place_id):
    r = (
        session.execute(
            text(f"SELECT {LOCATION_FIELDS} FROM discovery_locations WHERE id=:id"),
            {"id": place_id},
        )
        .mappings()
        .first()
    )
    return dict(r) if r else None


def observed_readings(session):
    result = {}
    for kind, model, product in [
        ("water", GaugeRevision, "pegelonline.w"),
        ("rainfall", RainRevision, "dwd.hourly_precipitation"),
        ("temperature", TemperatureRevision, "dwd.hourly_temperature"),
        ("discharge", DischargeRevision, "pegelonline.q"),
    ]:
        for point, revision, series in latest_points(session, model, product):
            stamp = point.window_end if kind == "rainfall" else point.observed_at
            value = getattr(
                point,
                {
                    "water": "level_cm",
                    "rainfall": "total_mm",
                    "temperature": "temperature_c",
                    "discharge": "discharge_m3_s",
                }[kind],
            )
            result.setdefault(series.entity_id, {})[kind] = dict(
                value=value,
                observedAt=iso(stamp),
                windowStart=iso(point.window_start) if kind == "rainfall" else None,
                unit={
                    "water": "cm",
                    "discharge": "m³/s",
                    "rainfall": "mm",
                    "temperature": "°C",
                }[kind],
                sourceUrl=revision.source_url,
                evidence=revision_metadata(revision),
                condition=point.condition if kind == "water" else None,
            )
    return result


def evaluate_stations(stations, now=None):
    now = now or datetime.now(UTC)
    for station in stations:
        for kind, reading in station["readings"].items():
            reading.update(
                freshness(
                    datetime.fromisoformat(reading["observedAt"]),
                    now,
                    2 if kind in ("water", "discharge") else 36,
                )
            )
    return stations


def station_rows(session, place_id=None):
    if place_id:
        sql = """SELECT s.id,s.name,s.source,s.river,s.products,ST_X(s.geom) AS longitude,ST_Y(s.geom) AS latitude,
            ST_Distance(s.geom::geography,p.geom::geography)/1000 AS "distanceKm",
            CASE WHEN a.geom IS NULL THEN NULL ELSE ST_Covers(a.geom,s.geom) END AS "inArea"
            FROM discovery_stations s CROSS JOIN discovery_locations p LEFT JOIN discovery_areas a ON a.id=p.ags
            WHERE p.id=:id AND s.active AND ST_DWithin(s.geom::geography,p.geom::geography,150000)
            ORDER BY s.geom::geography <-> p.geom::geography,s.id LIMIT 2500"""
    else:
        sql = """SELECT id,name,source,river,products,ST_X(geom) AS longitude,ST_Y(geom) AS latitude,
            NULL AS "distanceKm",NULL AS "inArea" FROM discovery_stations WHERE active ORDER BY id LIMIT 2500"""
    readings = observed_readings(session)
    return [
        dict(r, readings=readings.get(r["id"], {}))
        for r in session.execute(text(sql), {"id": place_id}).mappings()
    ]


def rank_stations(stations, topic):
    relevant = [s for s in stations if topic in s["products"]]
    radius = 50

    def usable(s):
        return s["readings"].get(topic, {}).get("status") == "current"

    while (
        radius < 150
        and sum(usable(s) and s["distanceKm"] <= radius for s in relevant) < 3
    ):
        radius += 50
    relevant = [dict(s) for s in relevant if s["distanceKm"] <= radius]
    local_rivers = {s["river"] for s in relevant if s["inArea"] and s.get("river")}
    for s in relevant:
        s["relation"] = (
            "inside"
            if s["inArea"]
            else "nearby" if s["inArea"] is False else "unknown_boundary"
        )
        s["hydrology"] = (
            "river_in_area" if s.get("river") in local_rivers else "unverified"
        )

    def key(s):
        r = s["readings"].get(topic, {})
        return (
            0 if usable(s) else 1 if r else 2,
            (
                0
                if topic not in ("water", "discharge")
                or s["hydrology"] == "river_in_area"
                else 1
            ),
            0 if s["inArea"] else 1,
            s["distanceKm"],
            s["id"],
        )

    relevant.sort(key=key)
    return {
        "radiusKm": radius,
        "stations": relevant[:30],
        "highlightedId": next((s["id"] for s in relevant if usable(s)), None),
        "matchingVersion": "nearby/1",
        "representative": False,
    }
