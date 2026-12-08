"""FastAPI dependencies. `current_member` is the single org-membership check every router uses (spec §6.2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from app.core.auth import TokenClaims, verify_token
from app.core.config import Settings, get_settings
from app.core.errors import unauthorized
from app.core.logging import user_id_var
from app.db import accounts
from app.db.pool import transaction


@dataclass(frozen=True)
class CurrentMember:
    user_id: UUID
    org_id: UUID
    org_name: str
    role: str
    email: str | None
    full_name: str | None


def current_claims(request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> TokenClaims:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise unauthorized("Missing session token. Sign in again.")
    claims = verify_token(token.strip(), settings)
    user_id_var.set(claims.user_id)
    return claims


def current_member(claims: Annotated[TokenClaims, Depends(current_claims)]) -> CurrentMember:
    with transaction() as conn:
        m = accounts.get_membership(conn, claims.user_id)
        if m is None:
            # The sign-up trigger normally creates this; fall back so older accounts still work.
            display = claims.full_name or (claims.email or "user").split("@")[0]
            try:
                accounts.create_personal_org(conn, claims.user_id, display)
            except Exception as exc:  # user row missing in auth.users -> token is for an unknown user
                raise unauthorized("Account not found. Sign up again.") from exc
            m = accounts.get_membership(conn, claims.user_id)
            if m is None:
                raise unauthorized("Account not found.")
    return CurrentMember(
        user_id=m.user_id,
        org_id=m.org_id,
        org_name=m.org_name,
        role=m.role,
        email=claims.email,
        full_name=m.full_name or claims.full_name,
    )


Member = Annotated[CurrentMember, Depends(current_member)]
