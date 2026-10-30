"""Explicit, atomic import of downloaded BKG GN250/VG250. Never called by a request."""

import csv
import hashlib
import json
import unicodedata
from pathlib import Path

from sqlalchemy import text


def normalize(value):
    value = (
        value.casefold()
        .replace("ä", "a")
        .replace("ö", "o")
        .replace("ü", "u")
        .replace("ß", "ss")
    )
    return "".join(
        c for c in unicodedata.normalize("NFKD", value) if not unicodedata.combining(c)
    )


def area_content_hash(document):
    # WFS timeStamp changes on every request; it is not a dataset revision.
    features = sorted(document["features"], key=lambda feature: feature["id"])
    return hashlib.sha256(
        json.dumps(features, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def import_places(engine, directory):
    directory = Path(directory)
    files = [directory / "GN250.csv", directory / "bkg-gem.json"]
    manifest = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    document = json.loads(files[1].read_text())
    if (
        not document.get("crs", {})
        .get("properties", {})
        .get("name", "")
        .endswith("4326")
    ):
        raise ValueError("unexpected_boundary_crs")
    semantic = {
        "GN250": manifest["GN250.csv"],
        "VG250": area_content_hash(document),
        "importer": "bkg/1",
    }
    manifest["semantic"] = semantic
    release = hashlib.sha256(json.dumps(semantic, sort_keys=True).encode()).hexdigest()
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(7342060917)"))
        if conn.scalar(
            text("SELECT 1 FROM discovery_releases WHERE id=:id"), {"id": release}
        ):
            return {"status": "unchanged", "release": release}
        areas = document["features"]
        settlements = [
            r
            for r in csv.DictReader(files[0].open(encoding="utf-8-sig"), delimiter=";")
            if r["OBA"] == "AX_Ortslage"
            and r["STAAT"] == "DE"
            and r["VIRTUELL"] == "Nein"
        ]
        if len(areas) < 10000 or len(settlements) < 10000:
            raise ValueError("incomplete_national_index")
        conn.execute(
            text(
                "CREATE TEMP TABLE incoming_areas (ags text, name text, geom geometry) ON COMMIT DROP"
            )
        )
        conn.execute(
            text(
                "INSERT INTO incoming_areas VALUES (:ags,:name,ST_SetSRID(ST_GeomFromGeoJSON(:geom),4326))"
            ),
            [
                {
                    "ags": r["properties"]["ags"],
                    "name": r["properties"]["gen"],
                    "geom": json.dumps(r["geometry"]),
                }
                for r in areas
            ],
        )
        conn.execute(
            text(
                """INSERT INTO discovery_areas SELECT ags,min(name),'municipality',
            ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_UnaryUnion(ST_Collect(geom))),3)),:release FROM incoming_areas GROUP BY ags
            ON CONFLICT(id) DO UPDATE SET name=excluded.name,geom=excluded.geom,release_id=excluded.release_id"""
            ),
            {"release": release},
        )
        conn.execute(text("UPDATE discovery_locations SET active=false"))
        rows = []
        for r in settlements:
            x, y = float(r["RECHTS"]), float(r["HOCH"])
            if not (200000 < x < 1000000 and 5000000 < y < 6500000) or not r["NAME"]:
                raise ValueError("invalid_settlement")
            rows.append(
                dict(
                    id="bkg:" + r["NNID"],
                    name=r["NAME"],
                    aliases=r["NAME2"],
                    search=normalize(
                        " ".join(
                            [
                                r["NAME"],
                                r["NAME2"],
                                r["GEMEINDE"],
                                r["KREIS"],
                                r["BUNDESLAND"],
                            ]
                        )
                    ),
                    municipality=r["GEMEINDE"],
                    district=r["KREIS"],
                    state=r["BUNDESLAND"],
                    ags=r["AGS"],
                    population=int(r["EWZ"] or r["EWZ_GER"] or 0),
                    x=x,
                    y=y,
                    release=release,
                )
            )
        statement = text(
            """INSERT INTO discovery_locations(id,name,aliases,search_name,municipality,district,state,ags,population,geom,release_id)
            VALUES(:id,:name,:aliases,:search,:municipality,:district,:state,:ags,:population,ST_Transform(ST_SetSRID(ST_MakePoint(:x,:y),25832),4326),:release)
            ON CONFLICT(id) DO UPDATE SET name=excluded.name,aliases=excluded.aliases,search_name=excluded.search_name,
            municipality=excluded.municipality,district=excluded.district,state=excluded.state,ags=excluded.ags,
            population=excluded.population,geom=excluded.geom,release_id=excluded.release_id,active=true"""
        )
        for offset in range(0, len(rows), 1000):
            conn.execute(statement, rows[offset : offset + 1000])
        conn.execute(
            text(
                "INSERT INTO discovery_releases(id,manifest) VALUES(:id,CAST(:manifest AS jsonb))"
            ),
            {"id": release, "manifest": json.dumps(manifest)},
        )
        conn.execute(
            text(
                "UPDATE environment_versions SET generation=generation+1 WHERE id IN ('views','metadata')"
            )
        )
    return {"status": "imported", "locations": len(rows), "release": release}


if __name__ == "__main__":
    import argparse
    from dotenv import load_dotenv

    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    args = parser.parse_args()
    load_dotenv(".env.local")
    from backend.models.database import engine
    from backend.models.geography import migrate_geography

    migrate_geography(engine)
    print(import_places(engine, args.directory))
