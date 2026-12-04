"""Map bounds reject invalid input before querying the database."""

import os
import unittest
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from backend.api.app import create_app
from backend.api.map_routes import map_bounds
from backend.platform.adapters import Sample, Station
from backend.platform.storage import store_catalog, store_samples


class MapBoundsTests(unittest.TestCase):
    def test_bounds_keep_coordinate_order(self):
        self.assertEqual(map_bounds("5.8,47.2,15.1,55.1"),
                         dict(west=5.8, south=47.2, east=15.1, north=55.1))

    def test_invalid_bounds_never_reach_the_database(self):
        client = TestClient(create_app())
        with patch("backend.api.map_routes.session_scope") as sessions:
            for bbox in ("", "1,2,3", "1,2,3,4,5", "nan,47,15,55",
                         "5,47,inf,55", "15,47,5,55", "5,55,15,47",
                         "-181,47,15,55", "5,47,181,55", "5,-91,15,55"):
                response = client.get("/api/discovery/map/places", params={"bbox": bbox})
                self.assertEqual(response.status_code, 400, bbox)
                self.assertEqual(response.json()["code"], "invalid_bounds")

            for params in ({"bbox": "5,47,15,55", "topic": "bogus"}, {"bbox": "nan,47,15,55"}):
                self.assertEqual(client.get("/api/discovery/map/stations", params=params).status_code, 400)
            sessions.assert_not_called()

DATABASE = os.getenv("DROPLET_TEST_DATABASE_URL")


@unittest.skipUnless(DATABASE, "Set DROPLET_TEST_DATABASE_URL for PostGIS map tests")
class MapPostGISTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(DATABASE)
        if not engine.url.database.endswith("_test"):
            raise ValueError("Use an isolated _test database for map tests")
        self.addCleanup(engine.dispose)
        connection = engine.connect()
        self.addCleanup(connection.close)
        transaction = connection.begin()
        self.addCleanup(transaction.rollback)

        @contextmanager
        def sessions():
            with Session(connection, join_transaction_mode="create_savepoint") as session:
                yield session
                session.commit()

        self.sessions = sessions
        self.enterContext(patch("backend.api.map_routes.session_scope", sessions))
        self.client = self.enterContext(TestClient(create_app()))
        self.prefix = "map-fixture-" + uuid4().hex
        with sessions() as session:
            for name, longitude, active, population in (("small", 10, True, 10), ("large", 10.1, True, 500),
                                                       ("outside", 11, True, 1000), ("inactive", 10, False, 1000)):
                session.execute(text("""
                    INSERT INTO discovery_locations
                    (id,name,aliases,search_name,municipality,district,state,ags,population,geom,release_id,active)
                    VALUES (:id,:name,'',:name,'','','','',:population,ST_SetSRID(ST_Point(:lon,50),4326),'fixture',:active)
                """), dict(id=f"{self.prefix}-{name}", name=name, population=population, lon=longitude, active=active))

    def test_place_bounds_active_filter_and_population_order(self):
        response = self.client.get("/api/discovery/map/places", params={"bbox": "9.9,49.9,10.2,50.1"})
        self.assertEqual(response.status_code, 200, response.text)
        places = [p for p in response.json()["places"] if p["id"].startswith(self.prefix)]
        self.assertEqual([p["name"] for p in places], ["large", "small"])
        self.assertEqual(places[0]["longitude"], 10.1)
        self.assertEqual(places[0]["latitude"], 50)


    def test_neighbourhoods_are_searchable_but_never_replace_their_city_on_the_map(self):
        from backend.repositories.discovery import search_places
        with self.sessions() as session:
            for name, longitude in (("Darmstadt", 10), ("Bessungen", 10.1)):
                session.execute(text("""
                    INSERT INTO discovery_locations(id,name,aliases,search_name,municipality,district,state,ags,population,geom,release_id,active)
                    VALUES(:id,:name,'',lower(:name),'Darmstadt','','',:ags,100,ST_SetSRID(ST_Point(:lon,50),4326),'fixture',true)
                """), dict(id=self.prefix+name,name=name,ags=self.prefix,lon=longitude))
            self.assertTrue(any(place['name']=='Bessungen' for place in search_places(session,'Bessungen')))
        for zoom in (5,10,16):
            response=self.client.get('/api/discovery/map/places',params={'bbox':'9.9,49.9,10.2,50.1','zoom':zoom})
            names=[place['name'] for place in response.json()['places']]
            self.assertIn('Darmstadt',names)
            self.assertNotIn('Bessungen',names)
        # A neighbourhood inside the viewport must not become the canonical city
        # just because the actual city centre is outside the viewport.
        response=self.client.get('/api/discovery/map/places',params={'bbox':'10.05,49.9,10.2,50.1','zoom':16})
        self.assertNotIn('Bessungen',[place['name'] for place in response.json()['places']])

    def test_stations_keep_zero_and_filter_topic_bounds_and_active_status(self):
        now = datetime.now(UTC).replace(microsecond=0)
        dataset = "dwd.hourly_temperature"
        with self.sessions() as session:
            store_catalog(session, "dwd", [
                Station(self.prefix + "-temp", "Temperature", 50, 10, {dataset: ("temperature",)}),
                Station(self.prefix + "-outside", "Outside", 50, 11, {dataset: ("temperature",)}),
                Station(self.prefix + "-inactive", "Inactive", 50, 10, {dataset: ("temperature",)}, active=False),
            ], now)
            store_samples(session, "dwd:" + self.prefix + "-temp", dataset, [
                Sample("temperature", now - timedelta(hours=1), now, 0, "hourly", "provisional", "https://example.test/data")
            ])
        response = self.client.get("/api/discovery/map/stations", params={"bbox": "9.9,49.9,10.2,50.1", "topic": "temperature"})
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertFalse(data["truncated"])
        self.assertEqual([s["name"] for s in data["stations"]], ["Temperature"])
        reading = data["stations"][0]["readings"]["temperature"]
        self.assertEqual(reading["value"], 0)
        self.assertEqual(reading["status"], "current")
        self.assertIsNone(data["stations"][0]["distanceKm"])
        response = self.client.get("/api/discovery/map/stations", params={"bbox": "9.9,49.9,10.2,50.1", "topic": "air"})
        self.assertEqual(response.json()["stations"], [])

    def test_dense_station_areas_are_bounded_and_report_truncation(self):
        with self.sessions() as session:
            session.execute(text("""
                INSERT INTO discovery_stations(id,name,source,geom,products,checked_at,active)
                SELECT :prefix || n,'Dense fixture','fixture',ST_SetSRID(ST_Point(12,53),4326),
                    '["water"]'::jsonb,now(),true FROM generate_series(1,1001) n
            """), dict(prefix=self.prefix))
            session.execute(text("""
                INSERT INTO discovery_stations(id,name,source,geom,products,checked_at,active)
                VALUES (:id,'Second provider','fixture-b',ST_SetSRID(ST_Point(12,53),4326),
                    '["water"]'::jsonb,now(),true)
            """), dict(id=self.prefix + "zz-other"))
        response = self.client.get("/api/discovery/map/stations", params={"bbox": "11.99,52.99,12.01,53.01"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["truncated"])
        self.assertEqual(len(response.json()["stations"]), 1000)
        self.assertIn(self.prefix + "zz-other", [station["id"] for station in response.json()["stations"]])
