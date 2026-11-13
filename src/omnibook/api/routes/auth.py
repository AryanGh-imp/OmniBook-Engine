"""Tenant login and identity; account provisioning remains an operational command."""

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from ...auth import authenticate
from ...db import models as m
from ...db.session import transaction
from ..dependencies import Verified
from ..schemas.auth import AccessToken, Identity, Login

router = APIRouter(tags=["authentication"])


@router.post("/auth/token", response_model=AccessToken)
def login(payload: Login, request: Request) -> AccessToken:
    limiter = request.app.state.login_limiter
    limiter.check(
        payload.tenant_id, payload.username, request.client.host if request.client else "unknown"
    )
    if not limiter.hash_slots.acquire(blocking=False):
        raise HTTPException(429, "Authentication capacity reached", headers={"Retry-After": "1"})
    try:
        try:
            identity = authenticate(
                request.app.state.engine,
                payload.tenant_id,
                payload.username,
                payload.password.get_secret_value(),
            )
            with transaction(request.app.state.engine, identity):
                pass
        except PermissionError:
            raise HTTPException(
                401, "Invalid credentials or membership", headers={"WWW-Authenticate": "Bearer"}
            ) from None
    finally:
        limiter.hash_slots.release()
    return AccessToken(
        access_token=request.app.state.tokens.issue(identity),
        expires_in=request.app.state.settings.access_token_seconds,
    )


@router.get("/auth/me", response_model=Identity)
def me(request: Request, identity: Verified) -> Identity:
    with transaction(request.app.state.engine, identity) as session:
        roles = list(
            session.scalars(
                select(m.Roles.code)
                .join(m.MembershipRoles, m.MembershipRoles.role_id == m.Roles.id)
                .join(
                    m.TenantMemberships,
                    (m.TenantMemberships.tenant_id == m.MembershipRoles.tenant_id)
                    & (m.TenantMemberships.id == m.MembershipRoles.membership_id),
                )
                .where(
                    m.TenantMemberships.tenant_id == identity.tenant_id,
                    m.TenantMemberships.user_id == identity.user_id,
                )
                .order_by(m.Roles.code)
            )
        )
        result = Identity(tenant_id=identity.tenant_id, user_id=identity.user_id, roles=roles)
    return result
