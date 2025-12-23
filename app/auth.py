import os
import time
from typing import Any, Dict, Optional

import httpx
from fastapi import Header, HTTPException, status
from jose import JWTError, jwt

from app.db import upsert_user_from_claims

CLERK_JWKS_URL = os.getenv("CLERK_JWKS_URL")
CLERK_ISSUER = os.getenv("CLERK_ISSUER")
CLERK_AUDIENCE = os.getenv("CLERK_AUDIENCE")

JWKS_CACHE_TTL_SECONDS = 600
_jwks_cache: Dict[str, Any] = {"exp": 0, "keys": None}


def _ensure_settings():
    missing = [
        name
        for name, value in [
            ("CLERK_JWKS_URL", CLERK_JWKS_URL),
            ("CLERK_ISSUER", CLERK_ISSUER),
            ("CLERK_AUDIENCE", CLERK_AUDIENCE),
        ]
        if not value
    ]
    if missing:
        raise RuntimeError(f"Missing Clerk configuration: {', '.join(missing)}")


async def _fetch_jwks() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=5.0) as client:
        response = await client.get(CLERK_JWKS_URL)
        response.raise_for_status()
        return response.json()


async def _get_jwks() -> Dict[str, Any]:
    now = time.time()
    if _jwks_cache["keys"] and now < _jwks_cache["exp"]:
        return _jwks_cache["keys"]

    keys = await _fetch_jwks()
    _jwks_cache["keys"] = keys
    _jwks_cache["exp"] = now + JWKS_CACHE_TTL_SECONDS
    return keys


async def decode_clerk_token(token: str) -> Dict[str, Any]:
    _ensure_settings()

    try:
        unverified = jwt.get_unverified_header(token)
    except JWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token header") from exc

    kid = unverified.get("kid")
    jwks = await _get_jwks()
    key_data = next((k for k in jwks.get("keys", []) if k.get("kid") == kid), None)
    if not key_data:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unable to find signing key")

    try:
        # python-jose can take a JWK dict directly
        claims = jwt.decode(
            token,
            key_data,
            algorithms=[key_data.get("alg", "RS256")],
            audience=CLERK_AUDIENCE,
            issuer=CLERK_ISSUER,
        )
        return claims
    except JWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token") from exc


async def require_clerk_user(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authorization header missing or invalid"
        )

    token = authorization.split(" ", 1)[1]
    claims = await decode_clerk_token(token)
    user = upsert_user_from_claims(claims)
    return {"claims": claims, **user}


async def verify_ws_token(token: str):
    """Verify WebSocket token and return user data."""
    try:
        claims = await decode_clerk_token(token)
        return upsert_user_from_claims(claims)
    except HTTPException as exc:
        # Re-raise HTTPException with proper detail
        raise exc
    except RuntimeError as exc:
        # Configuration errors
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Server configuration error: {str(exc)}"
        ) from exc
    except Exception as exc:
        # Any other unexpected errors
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token verification failed: {str(exc)}"
        ) from exc

