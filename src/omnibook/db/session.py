"""Transaction-scoped tenant context. The database account is server-only."""

from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class Principal:
    """Mint after authentication, never construct from HTTP user_id/tenant_id fields."""

    tenant_id: int
    user_id: int


def make_engine(url: str, *, allow_local_insecure: bool = False):
    parsed = make_url(url)
    if parsed.drivername != "postgresql+psycopg":
        raise ValueError("PostgreSQL with psycopg 3 is required")
    local = parsed.host in ("localhost", "127.0.0.1", "::1") and not any(
        key in parsed.query for key in ("host", "hostaddr", "service")
    )
    if not (allow_local_insecure and local) and parsed.query.get("sslmode") != "verify-full":
        raise ValueError("Remote connections require sslmode=verify-full and a trusted CA")
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_timeout=10,
        pool_recycle=900,
        hide_parameters=True,
        echo=False,
    )


@contextmanager
def transaction(engine, principal: Principal):
    if not isinstance(principal, Principal) or principal.tenant_id <= 0 or principal.user_id <= 0:
        raise ValueError("Verified principal required")
    try:
        with Session(engine, expire_on_commit=False) as session, session.begin():
            session.execute(
                text(
                    "SELECT set_config('omnibook.tenant_id',:t,true),set_config('omnibook.user_id',:u,true),set_config('TimeZone','UTC',true),set_config('statement_timeout','5000',true),set_config('lock_timeout','3000',true),set_config('idle_in_transaction_session_timeout','30000',true)"
                ),
                {"t": str(principal.tenant_id), "u": str(principal.user_id)},
            )
            unsafe = session.execute(
                text(
                    "SELECT r.rolsuper OR r.rolbypassrls OR r.rolcreaterole OR r.rolcreatedb OR r.rolreplication OR n.nspowner=r.oid OR pg_has_role(current_user,'omnibook_owner','MEMBER') FROM pg_roles r CROSS JOIN pg_namespace n WHERE r.rolname=current_user AND n.nspname='omnibook'"
                )
            ).scalar_one()
            if unsafe:
                raise PermissionError("Runtime must not use a privileged/schema-owner role")
            if not session.execute(text("SELECT omnibook.tenant_access()")).scalar_one():
                raise PermissionError("Inactive or foreign membership")
            session.info["principal"] = principal
            yield session
    except DBAPIError as error:
        from ..domain import DomainError

        state = getattr(error.orig, "sqlstate", None)
        if state == "42501":
            raise PermissionError("Operation is not permitted") from None
        public = DomainError("Database rejected the operation")
        public.code = (
            "database_busy"
            if state in ("40001", "40P01", "55P03", "57014")
            else "constraint_failed"
        )
        raise public from None


def lock_write(session: Session):
    principal = session.info.get("principal")
    if principal is None:
        raise PermissionError("Use a verified tenant transaction")
    session.execute(text("SELECT omnibook.lock_tenant(:t)"), {"t": principal.tenant_id})
    return principal
