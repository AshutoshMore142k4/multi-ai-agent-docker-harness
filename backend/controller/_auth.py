"""Login with Neon Auth. The browser sends a Managed Auth JWT; we verify it against the branch JWKS."""
import logging
from functools import lru_cache
from urllib.parse import urlsplit

import jwt
from fastapi import Header, HTTPException

from config import get_settings

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _jwks():
    return jwt.PyJWKClient(str(get_settings().jwks_url))


def current_user(authorization: str | None = Header(default=None)) -> str:
    """FastAPI dependency: returns the user id (JWT `sub`) or raises 401."""
    settings = get_settings()
    if not settings.jwks_url:
        if settings.forge_dev_no_auth:  # local dev without Neon Auth
            return "dev-user"
        raise HTTPException(500, "authentication is not configured")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "missing bearer token")
    token = authorization[7:]
    try:
        key = _jwks().get_signing_key_from_jwt(token)
        issuer = None
        if settings.neon_auth_base_url:  # Managed Auth issuer = origin of NEON_AUTH_BASE_URL
            parts = urlsplit(settings.neon_auth_base_url)
            issuer = f"{parts.scheme}://{parts.netloc}"
        claims = jwt.decode(
            token, key.key, algorithms=["EdDSA", "ES256", "RS256"], issuer=issuer,
            options={"verify_aud": False, "verify_iss": issuer is not None, "require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as e:
        log.info("rejected token: %s", e)  # the reason stays in our logs
        raise HTTPException(401, "invalid token") from e
    return claims["sub"]
