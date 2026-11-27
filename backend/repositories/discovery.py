"""Local geographic discovery. Selection ranks stations, never merges measurements."""

from datetime import UTC, datetime, timedelta
from sqlalchemy import text
from backend.services.place_import import normalize
from backend.repositories.water import freshness
from backend.platform.discovery import readings_for_stations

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


CURRENT_HOURS = {"water": 2, "discharge": 2, "air": 3, "temperature": 36, "rainfall": 36}


def snapshot_expiry(stations, now):
    # An unranked candidate can enter the current window and displace a primary.
    expiry = now + timedelta(minutes=10)
    for station in stations:
        for topic, reading in station["readings"].items():
            stamp = datetime.fromisoformat(reading["observedAt"])
            for boundary in (stamp - timedelta(minutes=5),
                             stamp + timedelta(hours=CURRENT_HOURS[topic], microseconds=1)):
                if now < boundary < expiry:
                    expiry = boundary
    return expiry


def evaluate_stations(stations, now=None):
    now = now or datetime.now(UTC)
    for station in stations:
        for kind, reading in station["readings"].items():
            reading.update(
                freshness(
                    datetime.fromisoformat(reading["observedAt"]),
                    now,
                    CURRENT_HOURS[kind],
                )
            )
            for pollutant in reading.get("pollutants", {}).values():
                pollutant.update(freshness(datetime.fromisoformat(pollutant["observedAt"]), now, 3))
    return stations


def station_rows(session, place_id=None, station_id=None):
    if place_id:
        sql = """SELECT s.id,s.name,s.source,s.river,s.products,s.metadata,ST_X(s.geom) AS longitude,ST_Y(s.geom) AS latitude,
            ST_Distance(s.geom::geography,p.geom::geography)/1000 AS "distanceKm",
            CASE WHEN a.geom IS NULL THEN NULL ELSE ST_Covers(a.geom,s.geom) END AS "inArea"
            FROM discovery_stations s CROSS JOIN discovery_locations p LEFT JOIN discovery_areas a ON a.id=p.ags
            WHERE p.id=:id AND s.active AND ST_DWithin(s.geom::geography,p.geom::geography,150000)
            ORDER BY s.geom::geography <-> p.geom::geography,s.id LIMIT 2500"""
    else:
        sql = """SELECT id,name,source,river,products,metadata,ST_X(geom) AS longitude,ST_Y(geom) AS latitude,
            NULL AS "distanceKm",NULL AS "inArea" FROM discovery_stations WHERE active ORDER BY id LIMIT 2500"""
    if station_id and not place_id:
        sql = sql.replace("WHERE active ORDER BY", "WHERE active AND id=:station_id ORDER BY")
    records = session.execute(text(sql), {"id": place_id, "station_id": station_id}).mappings().all()
    readings = readings_for_stations(session, [record["id"] for record in records])
    return [dict(record, readings=readings.get(record["id"], {})) for record in records]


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
            0 if topic != "air" or s["distanceKm"] <= 50 else 1,
            0 if topic != "air" or s.get("metadata", {}).get("stationType") == "background" else 1,
            s["distanceKm"],
            s["id"],
        )

    relevant.sort(key=key)
    return {
        "radiusKm": radius,
        "stations": relevant[:30],
        "highlightedId": next((s["id"] for s in relevant if usable(s)), None),
        "matchingVersion": "nearby/2",
        "representative": False,
    }



def summarize_topics(stations, topics):
    """Expose nearby readings by topic, preserving the station behind each reading."""
    by_id, summaries = {}, {}
    for topic in topics:
        ranked = rank_stations(stations, topic)
        candidates = ranked["stations"]
        for station in candidates:
            by_id.setdefault(station["id"], station)
        summaries[topic] = {
            "radiusKm": ranked["radiusKm"],
            "stationIds": [station["id"] for station in candidates],
            "primaryId": next((station["id"] for station in candidates if topic in station["readings"]), None),
        }
    return {"stations": list(by_id.values()), "topics": summaries, "representative": False}
