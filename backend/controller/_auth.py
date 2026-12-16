"""DLC: login with Neon Auth. The browser sends a Managed Auth JWT; we verify it against the branch JWKS."""
import os
from functools import lru_cache
from urllib.parse import urlsplit

import jwt
from fastapi import Header, HTTPException


def _jwks_url():
    """`neon env pull` writes only the auth base URL, so derive the JWKS URL from it."""
    base = os.getenv("NEON_AUTH_BASE_URL", "").rstrip("/")
    return os.getenv("NEON_AUTH_JWKS_URL") or (f"{base}/.well-known/jwks.json" if base else None)


@lru_cache(maxsize=1)
def _jwks():
    return jwt.PyJWKClient(_jwks_url())


def current_user(authorization: str | None = Header(default=None)) -> str:
    """FastAPI dependency: returns the user id (JWT `sub`) or raises 401."""
    if not _jwks_url():
        if os.getenv("FORGE_DEV_NO_AUTH") == "1":  # local dev without Neon Auth
            return "dev-user"
        raise HTTPException(500, "NEON_AUTH_BASE_URL is not set (run `neon env pull`)")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "missing bearer token")
    token = authorization[7:]
    try:
        key = _jwks().get_signing_key_from_jwt(token)
        base = os.getenv("NEON_AUTH_BASE_URL")
        issuer = None
        if base:  # Managed Auth issuer = origin of NEON_AUTH_BASE_URL
            parts = urlsplit(base)
            issuer = f"{parts.scheme}://{parts.netloc}"
        claims = jwt.decode(
            token, key.key, algorithms=["EdDSA", "ES256", "RS256"], issuer=issuer,
            options={"verify_aud": False, "verify_iss": issuer is not None},
        )
    except jwt.PyJWTError as e:
        raise HTTPException(401, f"invalid token: {e}") from e
    return claims["sub"]
