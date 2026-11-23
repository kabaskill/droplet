import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.api.app import create_app
from backend.auth.keycloak import demo_user


class PublicAccessTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app())

    @patch.dict("os.environ", {"AUTH_MODE": "keycloak"})
    def test_public_health_and_openapi_do_not_require_a_token(self):
        self.assertEqual(200, self.client.get("/healthz").status_code)
        document = self.client.get("/api/openapi.json").json()
        self.assertIn("/api/v1/observations", document["paths"])
        self.assertIn("/api/v1/trends", document["paths"])

    @patch.dict("os.environ", {"AUTH_MODE": "keycloak"})
    def test_private_actions_require_an_account(self):
        response = self.client.get("/api/water/places")
        self.assertEqual(401, response.status_code)
        self.assertEqual("unauthenticated", response.json()["code"])
        self.assertEqual("private, no-store", response.headers["Cache-Control"])

    def test_public_config_only_advertises_available_social_providers(self):
        for configured, expected in [("", []), ("github, unknown, google, github", ["google", "github"])]:
            with self.subTest(configured=configured), patch.dict("os.environ", {"KEYCLOAK_SOCIAL_PROVIDERS": configured}):
                response = self.client.get("/api/auth/config")
                self.assertEqual(200, response.status_code)
                self.assertEqual(expected, response.json()["providers"])

    def test_demo_identity_has_no_roles(self):
        self.assertNotIn("roles", demo_user())

    def test_legacy_data_and_ai_routes_are_retired(self):
        for route in ("/snapshots", "/analytics/summary", "/forecasts/outlook", "/ai/analyses"):
            self.assertEqual(404, self.client.get("/api" + route).status_code)
        self.assertEqual(404, self.client.post("/api/ai/analyze", json={}).status_code)

    def test_public_queries_reject_unbounded_or_ambiguous_parameters(self):
        for query in ("latitude=52&radius_km=10", "limit=201", "cursor=invalid",
                      "start=2020-01-01T00:00:00Z", "start=2026-09-01T00:00:00"):
            with self.subTest(query=query):
                response = self.client.get("/api/v1/observations?" + query)
                self.assertEqual(422, response.status_code)
                self.assertIn("code", response.json())
