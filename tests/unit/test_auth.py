import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException

from config import get_settings
from controller import _auth

KEY = Ed25519PrivateKey.generate()


@pytest.fixture
def neon_auth(monkeypatch):
    monkeypatch.delenv("NEON_AUTH_JWKS_URL", raising=False)
    monkeypatch.setenv("NEON_AUTH_BASE_URL", "https://auth.example.test/neondb/auth/")
    jwks = SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=KEY.public_key()))
    monkeypatch.setattr(_auth, "_jwks", lambda: jwks)


def token(**claims):
    body = {"sub": "alice", "iss": "https://auth.example.test", "exp": int(time.time()) + 60, **claims}
    return "Bearer " + jwt.encode(body, KEY, algorithm="EdDSA")


def test_jwks_url_is_derived_from_the_base_url(neon_auth):
    assert get_settings().jwks_url == "https://auth.example.test/neondb/auth/.well-known/jwks.json"


def test_valid_token_returns_the_user(neon_auth):
    assert _auth.current_user(token()) == "alice"


@pytest.mark.parametrize("header", [None, "Basic x", "Bearer nope"])
def test_missing_or_garbage_token_is_401(neon_auth, header):
    with pytest.raises(HTTPException) as e:
        _auth.current_user(header)
    assert e.value.status_code == 401


@pytest.mark.parametrize("claims", [{"exp": 1}, {"iss": "https://evil.test"}])
def test_expired_or_foreign_token_is_401(neon_auth, claims):
    with pytest.raises(HTTPException) as e:
        _auth.current_user(token(**claims))
    assert e.value.status_code == 401


def test_without_auth_config_requests_fail_closed(monkeypatch):
    for var in ("NEON_AUTH_JWKS_URL", "NEON_AUTH_BASE_URL", "FORGE_DEV_NO_AUTH"):
        monkeypatch.delenv(var, raising=False)
    with pytest.raises(HTTPException) as e:
        _auth.current_user(None)
    assert e.value.status_code == 500
    monkeypatch.setenv("FORGE_DEV_NO_AUTH", "1")
    get_settings.cache_clear()
    assert _auth.current_user(None) == "dev-user"
