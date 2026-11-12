"""Atomic PostgreSQL commands. Call inside transaction(engine, verified_principal)."""

import copy
import secrets
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import inspect, select, text
from sqlalchemy.dialects.postgresql import JSONB

from .db import models as m
from .db.session import lock_write
from .domain import (
    DomainError,
    amount,
    custom_input,
    fields,
    json_object,
    validate_pattern,
    validate_schema,
)


def _get(session, cls, identifier):
    row = session.get(
        cls, (session.info["principal"].tenant_id, identifier), populate_existing=True
    )
    if row is None:
        raise DomainError("Record missing or access denied")
    return row


def _lock_booking(session, customer_id, resources, appointments=()):
    session.execute(
        text("SELECT omnibook.lock_booking_rows(:t,:c,CAST(:r AS bigint[]),CAST(:a AS bigint[]))"),
        {
            "t": session.info["principal"].tenant_id,
            "c": customer_id,
            "r": sorted(set(resources)),
            "a": sorted(set(appointments)),
        },
    )


def book(
    session,
    *,
    customer_id: int,
    resource_service_id: int,
    start_at: datetime,
    form_schema_id=None,
    custom_data=None,
    agreed_amount=None,
    replaces_appointment_id=None,
):
    principal = lock_write(session)
    if start_at.tzinfo is None or start_at.utcoffset() is None:
        raise DomainError("Timezone-aware start time required")
    start_at = start_at.astimezone(timezone.utc)
    if start_at < datetime.now(timezone.utc):
        raise DomainError("New booking cannot start in the past")
    pair = _get(session, m.ResourceServices, resource_service_id)
    _lock_booking(
        session,
        customer_id,
        [pair.resource_id],
        [replaces_appointment_id] if replaces_appointment_id else [],
    )
    customer = _get(session, m.Customers, customer_id)
    resource = _get(session, m.BookingResources, pair.resource_id)
    service = _get(session, m.Services, pair.service_id)
    business = session.get(m.Tenants, principal.tenant_id, populate_existing=True)
    cfg = session.get(m.TenantConfig, principal.tenant_id, populate_existing=True)
    if (
        any(x.status != "ACTIVE" for x in [pair, resource, service, business])
        or resource.kind == "STAFF"
        and not cfg.enabled_modules.get("providers", False)
    ):
        raise DomainError("Booking target is inactive")
    fields(session, customer, "CUSTOMER", required_only=True)
    fields(session, service, "SERVICE", required_only=True)
    total = service.duration_minutes + service.buffer_time_minutes
    end = start_at + timedelta(minutes=total)
    if not session.execute(
        text("SELECT omnibook.slot_available(:t,:pair,:a,:b)"),
        {"t": principal.tenant_id, "pair": pair.id, "a": start_at, "b": end},
    ).scalar_one():
        raise DomainError("Time is unavailable")
    occupied = session.scalar(
        select(m.Appointments.id)
        .join(
            m.ResourceServices,
            (m.ResourceServices.tenant_id == m.Appointments.tenant_id)
            & (m.ResourceServices.id == m.Appointments.resource_service_id),
        )
        .where(
            m.Appointments.tenant_id == principal.tenant_id,
            m.ResourceServices.resource_id == pair.resource_id,
            m.Appointments.status.not_in(["CANCELLED_BY_CUSTOMER", "CANCELLED_BY_PROVIDER"]),
            m.Appointments.start_at < end,
            m.Appointments.occupied_until > start_at,
        )
        .limit(1)
    )
    # PostgreSQL deferred checks also enforce overlaps against rows hidden by RLS.
    if occupied is not None:
        raise DomainError("Resource is already booked")
    value = service.base_price if agreed_amount is None else amount(agreed_amount)
    if (
        agreed_amount is not None
        and not session.execute(
            text("SELECT omnibook.has_role(:t,:u,ARRAY['ADMIN','RECEPTIONIST'])"),
            {"t": principal.tenant_id, "u": principal.user_id},
        ).scalar_one()
    ):
        raise PermissionError("Price override requires staff permission")
    record = m.Appointments(
        tenant_id=principal.tenant_id,
        tracking_code=secrets.token_urlsafe(18),
        customer_id=customer_id,
        resource_service_id=pair.id,
        start_at=start_at,
        duration_at_booking=service.duration_minutes,
        buffer_at_booking=service.buffer_time_minutes,
        amount_at_booking=amount(value),
        currency=service.currency,
        status="PENDING",
        form_schema_id=form_schema_id,
        custom_intake_data=copy.deepcopy(json_object(custom_data, allow_none=True)),
        replaces_appointment_id=replaces_appointment_id,
    )
    custom_input(session, record, "APPOINTMENT", service_id=pair.service_id)
    fields(session, record, "APPOINTMENT", supplied={"form_schema_id"})
    session.add(record)
    session.flush()
    session.execute(
        text("SELECT omnibook.add_event(:t,:a,NULL,'PENDING',:u,NULL)"),
        {"t": principal.tenant_id, "a": record.id, "u": principal.user_id},
    )
    return record


def change_status(session, appointment_id: int, new_status: str, *, reason=None):
    principal = lock_write(session)
    record = _get(session, m.Appointments, appointment_id)
    pair = _get(session, m.ResourceServices, record.resource_service_id)
    _lock_booking(session, record.customer_id, [pair.resource_id], [record.id])
    previous = record.status
    from .domain import CONTRACT

    if new_status not in CONTRACT["transitions"].get(previous, []):
        raise DomainError("Invalid status transition")
    record.status = new_status
    session.flush()
    session.execute(
        text("SELECT omnibook.add_event(:t,:a,:p,:n,:u,:why)"),
        {
            "t": principal.tenant_id,
            "a": record.id,
            "p": previous,
            "n": new_status,
            "u": principal.user_id,
            "why": reason,
        },
    )
    return record


def reschedule(
    session,
    appointment_id: int,
    *,
    resource_service_id: int,
    start_at: datetime,
    form_schema_id=None,
    custom_data=None,
    agreed_amount=None,
    reason=None,
):
    principal = lock_write(session)
    old = _get(session, m.Appointments, appointment_id)
    old_pair = _get(session, m.ResourceServices, old.resource_service_id)
    new_pair = _get(session, m.ResourceServices, resource_service_id)
    _lock_booking(session, old.customer_id, [old_pair.resource_id, new_pair.resource_id], [old.id])
    if old.status not in ("PENDING", "CONFIRMED"):
        raise DomainError("Only active bookings can be rescheduled")
    if (
        session.scalar(
            select(m.Appointments.id).where(
                m.Appointments.tenant_id == principal.tenant_id,
                m.Appointments.replaces_appointment_id == old.id,
            )
        )
        is not None
    ):
        raise DomainError("Booking already has a replacement")
    manager = session.execute(
        text(
            "SELECT omnibook.has_role(:t,:u,ARRAY['ADMIN','RECEPTIONIST']) OR (omnibook.has_role(:t,:u,ARRAY['PROVIDER']) AND omnibook.own_provider(:t,:r))"
        ),
        {"t": principal.tenant_id, "u": principal.user_id, "r": old_pair.resource_id},
    ).scalar_one()
    change_status(
        session,
        old.id,
        "CANCELLED_BY_PROVIDER" if manager else "CANCELLED_BY_CUSTOMER",
        reason=reason,
    )
    return book(
        session,
        customer_id=old.customer_id,
        resource_service_id=resource_service_id,
        start_at=start_at,
        form_schema_id=form_schema_id,
        custom_data=custom_data,
        agreed_amount=agreed_amount,
        replaces_appointment_id=old.id,
    )


def _prepare_values(cls, values):
    for column in inspect(cls).columns:
        if isinstance(column.type, JSONB) and column.name in values:
            values[column.name] = json_object(values[column.name])
    if cls is m.FormSchemas and "definition" in values:
        validate_schema(values["definition"])
    if cls is m.FieldPolicies and "schema" in values.get("validation_rules", {}):
        validate_schema(values["validation_rules"]["schema"])
    if cls is m.FieldPolicies and "pattern" in values.get("validation_rules", {}):
        validate_pattern(values["validation_rules"]["pattern"])
    return values


def create_record(session, cls, **values):
    """Trusted server selects cls. Business callers never submit table identifiers."""
    principal = lock_write(session)
    if cls in (m.Appointments, m.AppointmentLogs, m.Tenants, m.TenantConfig, m.Users, m.Roles):
        raise DomainError("Use the dedicated booking/provisioning command")
    allowed = {c.name for c in inspect(cls).columns} - {"tenant_id"}
    if set(values) - allowed:
        raise DomainError("Unknown/protected field")
    if "id" in values and cls is not m.Providers:
        raise DomainError("IDs are allocated by PostgreSQL")
    if cls is m.FormSchemas and "definition" not in values:
        raise DomainError("Form definition is required")
    if cls in (m.Customers, m.Providers):
        values.setdefault("custom_data", {})
    values = _prepare_values(cls, values)
    for k in ("base_price", "amount_at_booking"):
        if k in values:
            values[k] = amount(values[k])
    record = cls(tenant_id=principal.tenant_id, **copy.deepcopy(values))
    if cls in (m.Customers, m.Providers):
        custom_input(session, record, "CUSTOMER" if cls is m.Customers else "PROVIDER")
    session.add(record)
    session.flush()
    return record


def update_record(session, cls, identifier, **changes):
    principal = lock_write(session)
    if cls in (m.Appointments, m.AppointmentLogs, m.Users, m.Roles):
        raise DomainError("Use a dedicated command")
    protected = {c.name for c in inspect(cls).primary_key} | {"tenant_id"}
    if set(changes) - {c.name for c in inspect(cls).columns} or set(changes) & protected:
        raise DomainError("Unknown/protected field")
    record = (
        session.get(cls, principal.tenant_id, populate_existing=True)
        if cls in (m.Tenants, m.TenantConfig)
        else _get(session, cls, identifier)
    )
    if record is None:
        raise DomainError("Record missing or access denied")
    changes = _prepare_values(cls, changes)
    if cls in (m.Customers, m.Providers) and {"form_schema_id", "custom_data"} & changes.keys():
        candidate = cls(
            tenant_id=record.tenant_id,
            form_schema_id=changes.get("form_schema_id", record.form_schema_id),
            custom_data=changes.get("custom_data", record.custom_data),
        )
        custom_input(session, candidate, "CUSTOMER" if cls is m.Customers else "PROVIDER")
    if cls is m.Services and "base_price" in changes:
        changes["base_price"] = amount(changes["base_price"])
    for key, value in changes.items():
        setattr(record, key, copy.deepcopy(value))
    session.flush()
    return record


def create_resource(session, *, name: str, kind: str, provider_data=None):
    principal = lock_write(session)
    if provider_data is not None and not isinstance(provider_data, dict):
        raise DomainError("Provider profile must be an object")
    if provider_data is not None and {"id", "tenant_id"} & provider_data.keys():
        raise DomainError("Provider identity is allocated with its resource")
    if kind not in ("STAFF", "BUSINESS_CALENDAR"):
        raise DomainError("Invalid resource kind")
    if kind == "STAFF" and not session.get(
        m.TenantConfig, principal.tenant_id, populate_existing=True
    ).enabled_modules.get("providers", False):
        raise DomainError("Providers are disabled")
    if kind == "BUSINESS_CALENDAR" and provider_data:
        raise DomainError("Business calendar has no provider profile")
    resource = create_record(session, m.BookingResources, name=name, kind=kind, status="ACTIVE")
    if kind == "STAFF":
        profile = copy.deepcopy(provider_data or {})
        profile.setdefault("personnel_code", secrets.token_urlsafe(12))
        profile.setdefault("custom_data", {})
        create_record(session, m.Providers, id=resource.id, **profile)
    return resource


def available_slots(session, resource_service_id: int, day: date, step_minutes: int = 15):
    if not 1 <= step_minutes <= 120:
        raise DomainError("Invalid slot step")
    p = session.info["principal"]
    pair = _get(session, m.ResourceServices, resource_service_id)
    service = _get(session, m.Services, pair.service_id)
    resource = _get(session, m.BookingResources, pair.resource_id)
    if any(x.status != "ACTIVE" for x in [pair, service, resource]):
        return []
    zone = ZoneInfo(session.get(m.Tenants, p.tenant_id, populate_existing=True).timezone)
    local_start = datetime.combine(day, time.min)
    result = []
    for minute in range(0, 1440, step_minutes):
        wall = local_start + timedelta(minutes=minute)
        candidates = set()
        for fold in (0, 1):
            utc = wall.replace(tzinfo=zone, fold=fold).astimezone(timezone.utc)
            if utc.astimezone(zone).replace(tzinfo=None) == wall:
                candidates.add(utc)
        if len(candidates) != 1:
            continue
        start = candidates.pop()
        end = start + timedelta(minutes=service.duration_minutes + service.buffer_time_minutes)
        if start < datetime.now(timezone.utc):
            continue
        if session.execute(
            text("SELECT omnibook.slot_available(:t,:pair,:a,:b)"),
            {"t": p.tenant_id, "pair": pair.id, "a": start, "b": end},
        ).scalar_one():
            result.append(start)
    return result


def delete_record(session, cls, identifier):
    """Delete unused optional records; PostgreSQL protects references and history."""
    lock_write(session)
    if cls in (
        m.Appointments,
        m.AppointmentLogs,
        m.Tenants,
        m.TenantConfig,
        m.Users,
        m.Roles,
        m.MembershipRoles,
    ):
        raise DomainError("Use a dedicated command")
    row = _get(session, cls, identifier)
    session.delete(row)
    session.flush()


def assign_role(session, membership_id: int, role_code: str):
    p = lock_write(session)
    role = session.scalar(select(m.Roles).where(m.Roles.code == role_code))
    if role is None:
        raise DomainError("Unknown role")
    row = m.MembershipRoles(tenant_id=p.tenant_id, membership_id=membership_id, role_id=role.id)
    session.add(row)
    session.flush()
    return row


def revoke_role(session, membership_id: int, role_code: str):
    p = lock_write(session)
    role = session.scalar(select(m.Roles).where(m.Roles.code == role_code))
    if role is None:
        raise DomainError("Unknown role")
    row = session.get(m.MembershipRoles, (p.tenant_id, membership_id, role.id))
    if row is None:
        raise DomainError("Role assignment missing")
    session.delete(row)
    session.flush()
