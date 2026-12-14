"""Supabase JWT verification (spec §2.3, §6.1 Spoofing).

Signature, issuer, audience and expiry are checked on every request. New Supabase projects
sign tokens with asymmetric keys published at the JWKS endpoint; legacy projects use a shared
HS256 secret (SUPABASE_JWT_SECRET). Both are supported.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import jwt
from jwt import PyJWKClient

from app.core.config import Settings
from app.core.errors import unauthorized

ASYMMETRIC_ALGS = ["ES256", "RS256", "EdDSA"]


@dataclass(frozen=True)
class TokenClaims:
    user_id: str
    email: str | None
    full_name: str | None


@lru_cache(maxsize=4)
def _jwks_client(url: str) -> PyJWKClient:
    return PyJWKClient(url, cache_keys=True, lifespan=3600, timeout=10)


def verify_token(token: str, settings: Settings) -> TokenClaims:
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise unauthorized("Invalid session token.") from exc

    alg = header.get("alg")
    options: Any = {"require": ["exp", "sub", "aud", "iss"]}
    try:
        if alg == "HS256":
            if not settings.supabase_jwt_secret:
                raise unauthorized("Invalid session token.")
            claims = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience=settings.jwt_audience,
                issuer=settings.jwt_issuer,
                options=options,
                leeway=settings.jwt_leeway_seconds,
            )
        elif alg in ASYMMETRIC_ALGS:
            key = _jwks_client(settings.jwks_url).get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token,
                key,
                algorithms=ASYMMETRIC_ALGS,
                audience=settings.jwt_audience,
                issuer=settings.jwt_issuer,
                options=options,
                leeway=settings.jwt_leeway_seconds,
            )
        else:
            raise unauthorized("Invalid session token.")
    except jwt.ExpiredSignatureError as exc:
        raise unauthorized("Your session expired. Sign in again.") from exc
    except jwt.PyJWTError as exc:
        raise unauthorized("Invalid session token.") from exc

    meta = claims.get("user_metadata") or {}
    return TokenClaims(
        user_id=str(claims["sub"]),
        email=claims.get("email"),
        full_name=meta.get("full_name") or meta.get("name"),
    )
