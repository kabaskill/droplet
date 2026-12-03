import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from backend.auth.session import AuthError, validate_access_token


class TokenTests(unittest.TestCase):
    def setUp(self):
        sessions = patch('backend.auth.session.session_scope')
        self.session = sessions.start().return_value.__enter__.return_value
        self.session.scalar.return_value = True
        self.addCleanup(sessions.stop)
        self.key = Ed25519PrivateKey.generate()
        self.claims = dict(sub='alice', iss='http://localhost:5173/auth', aud='droplet-api',
                           sid='session-alice', iat=int(time.time()), exp=int(time.time()) + 300, name='Alice')
        self.client = patch('backend.auth.session.jwks_client')
        client = self.client.start().return_value
        client.get_signing_key_from_jwt.return_value = SimpleNamespace(key=self.key.public_key())
        self.addCleanup(self.client.stop)

    def token(self, changes=None):
        return jwt.encode(self.claims | (changes or {}), self.key, algorithm='EdDSA')

    def test_signed_api_token_identifies_its_subject(self):
        self.assertEqual('alice', validate_access_token(self.token())['subject'])

    def test_revoked_sessions_reject_otherwise_valid_tokens(self):
        self.session.scalar.return_value = False
        with self.assertRaises(AuthError):
            validate_access_token(self.token())

    def test_wrong_issuer_audience_expiry_and_subject_are_rejected(self):
        for claims in ({'iss': 'https://other.example/auth'}, {'aud': 'other-api'},
                       {'exp': 1}, {'sub': ''}, {'sub': 42}):
            with self.subTest(claims=claims), self.assertRaises(AuthError):
                validate_access_token(self.token(claims))

    def test_unsigned_and_wrongly_signed_tokens_are_rejected(self):
        other = Ed25519PrivateKey.generate()
        for token in (jwt.encode(self.claims, other, algorithm='EdDSA'),
                      jwt.encode(self.claims, key=None, algorithm='none')):
            with self.assertRaises(AuthError):
                validate_access_token(token)
