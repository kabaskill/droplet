"""Retired state selections cannot re-enter the city workflow or cross accounts."""
import os
from contextlib import contextmanager
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.models.water_migrations import migrate_water_schema
from backend.api.app import create_app
from backend.models.water import SavedPlace
from backend.tests.test_water_observations import WaterDatabaseCase


class CityPlaceTests(WaterDatabaseCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool,
                                    connect_args={"check_same_thread": False})
        migrate_water_schema(self.engine)
        self.session = Session(self.engine)
        self.client = TestClient(create_app())
        @contextmanager
        def sessions():
            yield self.session
        self.stack = []
        for p in [patch('backend.api.water_routes.session_scope', sessions),
                  patch.dict(os.environ, {'AUTH_MODE':'better-auth'}),
                  patch('backend.auth.dependencies.validate_access_token', side_effect=lambda token: {'subject':token})]:
            p.start()
            self.stack.append(p)
        self.headers = {'Authorization':'Bearer alice'}

    def tearDown(self):
        for p in reversed(self.stack):
            p.stop()
        super().tearDown()

    def test_legacy_endpoints_are_gone(self):
        for route in ['/regions', '/regions/bavaria', '/regions/bavaria/recent', '/gauges/example']:
            self.assertEqual(404, self.client.get('/api/water'+route).status_code)

    def test_cannot_create_or_promote_state_place(self):
        self.assertEqual(404, self.client.put('/api/water/places/bavaria', headers=self.headers, json={'isDefault':True}).status_code)

    def test_existing_state_is_visible_for_explicit_removal_and_account_isolated(self):
        for subject in ['alice','bob']:
            self.session.add(SavedPlace(user_subject=subject,region_id='bavaria',is_default=True))
        self.session.commit()
        response = self.client.get('/api/water/places', headers=self.headers)
        self.assertEqual([{'regionId':'bavaria','isDefault':True}], response.json())
        self.assertEqual('private, no-store',response.headers['Cache-Control'])
        self.assertEqual(200,self.client.delete('/api/water/places/bavaria',headers=self.headers).status_code)
        self.session.flush()
        self.assertEqual([],self.client.get('/api/water/places',headers=self.headers).json())
        self.assertIsNotNone(self.session.get(SavedPlace,('bob','bavaria')))

    def test_saved_locations_require_authentication(self):
        self.assertEqual(401,self.client.get('/api/water/places').status_code)
        self.assertEqual(401,self.client.delete('/api/water/places/bavaria').status_code)
