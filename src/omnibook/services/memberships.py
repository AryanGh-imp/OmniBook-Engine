"""Administrator-only membership summaries with directory usernames and roles."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import models as m
from ..db.session import Principal


@dataclass(frozen=True, slots=True)
class MembershipSummary:
    id: int
    user_id: int
    supervisor_membership_id: int | None
    status: str
    username: str
    roles: list[str]


def membership_summaries(
    session: Session, memberships: Sequence[m.TenantMemberships]
) -> list[MembershipSummary]:
    """Join tenant-scoped usernames and sorted role codes for membership views."""
    if not memberships:
        return []
    principal = session.info.get("principal")
    if not isinstance(principal, Principal):
        raise PermissionError("Use a verified tenant transaction")
    membership_ids = [row.id for row in memberships]
    user_ids = {row.user_id for row in memberships}
    usernames = {
        row[0]: row[1]
        for row in session.execute(
            select(m.Users.id, m.Users.username).where(m.Users.id.in_(user_ids))
        ).all()
    }
    roles: dict[int, list[str]] = {membership_id: [] for membership_id in membership_ids}
    role_rows = session.execute(
        select(m.MembershipRoles.membership_id, m.Roles.code)
        .join(m.Roles, m.Roles.id == m.MembershipRoles.role_id)
        .where(
            m.MembershipRoles.tenant_id == principal.tenant_id,
            m.MembershipRoles.membership_id.in_(membership_ids),
        )
        .order_by(m.MembershipRoles.membership_id, m.Roles.code)
    ).all()
    for membership_id, code in role_rows:
        roles[membership_id].append(code)
    summaries: list[MembershipSummary] = []
    for row in memberships:
        username = usernames.get(row.user_id)
        if username is None:
            # RLS hides users outside the active tenant; never invent or expose one.
            continue
        summaries.append(
            MembershipSummary(
                id=row.id,
                user_id=row.user_id,
                supervisor_membership_id=row.supervisor_membership_id,
                status=row.status,
                username=username,
                roles=roles.get(row.id, []),
            )
        )
    return summaries
