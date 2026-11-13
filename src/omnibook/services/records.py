"""Validated record changes and atomic resource/provider creation."""

import copy
import secrets
from typing import Any

from sqlalchemy import inspect
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from ..db import models as m
from ..db.session import lock_write
from ..domain import (
    DomainError,
    amount,
    custom_input,
    json_object,
    validate_pattern,
    validate_schema,
)
from ._queries import Model, _tenant_record, get_record, validate_identifier


def _prepare_values(cls: type[m.Base], values: dict[str, Any]) -> dict[str, Any]:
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


def create_record(session: Session, cls: type[Model], **values: Any) -> Model:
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


def update_record(
    session: Session, cls: type[Model], identifier: int | str, **changes: Any
) -> Model:
    validate_identifier(cls, identifier)
    principal = lock_write(session)
    if cls in (m.Appointments, m.AppointmentLogs, m.Users, m.Roles, m.MembershipRoles):
        raise DomainError("Use a dedicated command")
    protected = {c.name for c in inspect(cls).primary_key} | {"tenant_id"}
    if set(changes) - {c.name for c in inspect(cls).columns} or set(changes) & protected:
        raise DomainError("Unknown/protected field")
    if cls in (m.Tenants, m.TenantConfig) and identifier != principal.tenant_id:
        raise DomainError("Record missing or access denied")
    record = (
        session.get(cls, identifier, populate_existing=True)
        if cls in (m.Tenants, m.TenantConfig)
        else get_record(session, cls, identifier)
    )
    if record is None:
        raise DomainError("Record missing or access denied")
    changes = _prepare_values(cls, changes)
    if (
        isinstance(record, (m.Customers, m.Providers))
        and {"form_schema_id", "custom_data"} & changes.keys()
    ):
        candidate = type(record)(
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


def create_resource(
    session: Session, *, name: str, kind: str, provider_data=None
) -> m.BookingResources:
    lock_write(session)
    if provider_data is not None and not isinstance(provider_data, dict):
        raise DomainError("Provider profile must be an object")
    if provider_data is not None and {"id", "tenant_id"} & provider_data.keys():
        raise DomainError("Provider identity is allocated with its resource")
    if kind not in ("STAFF", "BUSINESS_CALENDAR"):
        raise DomainError("Invalid resource kind")
    if kind == "STAFF" and not _tenant_record(session, m.TenantConfig).enabled_modules.get(
        "providers", False
    ):
        raise DomainError("Providers are disabled")
    if kind == "BUSINESS_CALENDAR" and provider_data:
        raise DomainError("Business calendar has no provider profile")
    with session.begin_nested():
        resource = create_record(session, m.BookingResources, name=name, kind=kind, status="ACTIVE")
        if kind == "STAFF":
            profile = copy.deepcopy(provider_data or {})
            profile.setdefault("personnel_code", secrets.token_urlsafe(12))
            profile.setdefault("custom_data", {})
            create_record(session, m.Providers, id=resource.id, **profile)
        return resource


def delete_record(session: Session, cls: type[m.Base], identifier: int | str) -> None:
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
    row = get_record(session, cls, identifier)
    session.delete(row)
    session.flush()
