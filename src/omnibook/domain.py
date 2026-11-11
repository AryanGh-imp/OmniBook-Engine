"""Shared field and form validation for the booking domain."""

import json
import re
from datetime import date, datetime, timezone
from decimal import Decimal, DecimalException
from pathlib import Path
from typing import Any

import jsonschema
from sqlalchemy import select

from .db import models as m

CONTRACT = json.loads(Path(__file__).with_name("domain_contract.json").read_text(encoding="utf8"))
SCHEMA_KEYS = {
    "$schema",
    "$id",
    "$defs",
    "$ref",
    "title",
    "description",
    "default",
    "examples",
    "type",
    "properties",
    "required",
    "additionalProperties",
    "items",
    "minItems",
    "maxItems",
    "minLength",
    "maxLength",
    "minimum",
    "maximum",
    "enum",
    "const",
    "pattern",
    "allOf",
    "anyOf",
    "oneOf",
    "not",
}


class DomainError(ValueError):
    code = "validation_failed"


def validate_schema(definition):
    try:
        jsonschema.Draft202012Validator.check_schema(definition)
    except jsonschema.SchemaError:
        raise DomainError("Invalid form definition") from None

    def walk(node, depth=0):
        if depth > 32:
            raise DomainError("Unsupported SQL form schema")
        if isinstance(node, bool):
            return
        if not isinstance(node, dict) or set(node) - SCHEMA_KEYS:
            raise DomainError("Unsupported SQL form schema")
        if "$ref" in node and not node["$ref"].startswith("#/"):
            raise DomainError("Only local non-root references are supported")
        if "type" in node and not isinstance(node["type"], str):
            raise DomainError("SQL form types must be single strings")
        for k in ("properties", "$defs"):
            for child in node.get(k, {}).values():
                walk(child, depth + 1)
        for k in ("items", "additionalProperties", "not"):
            if k in node:
                walk(node[k], depth + 1)
        for k in ("allOf", "anyOf", "oneOf"):
            for child in node.get(k, []):
                walk(child, depth + 1)

    walk(definition)


def amount(value):
    try:
        result = Decimal(str(value))
    except (DecimalException, ValueError, TypeError):
        raise DomainError("Invalid money amount") from None
    if (
        not result.is_finite()
        or result < 0
        or result >= Decimal("10000000000000000")
        or result != result.quantize(Decimal(".01"))
    ):
        raise DomainError("Amount must be finite, nonnegative and have at most two decimals")
    return result


def module_for(scope, key):
    return {
        "category_id": "categories",
        "form_schema_id": "forms",
        "address": "customer_addresses",
        "contact_phone": "provider_phones" if scope == "PROVIDER" else "customer_phones",
        "membership_id": "provider_login" if scope == "PROVIDER" else "customer_login",
    }.get(key)


def fields(session, record, scope, *, supplied=None, required_only=False):
    cfg = session.get(m.TenantConfig, record.tenant_id)
    policies = {
        p.field_key: p
        for p in session.scalars(
            select(m.FieldPolicies).where(
                m.FieldPolicies.tenant_id == record.tenant_id, m.FieldPolicies.target_scope == scope
            )
        )
    }
    value: Any
    for key in CONTRACT["field_registry"][scope]:
        p = policies.get(key)
        mode = p.mode if p else "OPTIONAL"
        rules = p.validation_rules if p else {}
        if required_only and mode != "REQUIRED":
            continue
        if key == "contact_phone":
            cls, owner = (
                (m.ProviderPhones, m.ProviderPhones.provider_id)
                if scope == "PROVIDER"
                else (m.CustomerPhones, m.CustomerPhones.customer_id)
            )
            value = list(
                session.scalars(
                    select(cls.phone_number).where(
                        cls.tenant_id == record.tenant_id, owner == record.id
                    )
                )
            )
        elif key == "address":
            value = [
                {c.name: getattr(r, c.name) for c in r.__table__.columns}
                for r in session.scalars(
                    select(m.CustomerAddresses).where(
                        m.CustomerAddresses.tenant_id == record.tenant_id,
                        m.CustomerAddresses.customer_id == record.id,
                    )
                )
            ]
        else:
            value = getattr(record, key, None)
        if isinstance(value, date):
            value = value.isoformat()
        present = value is not None and value != [] and value != ""
        if mode == "REQUIRED" and not present:
            raise DomainError("A business-required field is missing")
        if not present or (supplied is not None and key not in supplied and not required_only):
            continue
        feature = module_for(scope, key)
        if not required_only and (
            mode == "DISABLED" or (feature and not cfg.enabled_modules.get(feature, False))
        ):
            raise DomainError("This field is disabled")
        if "schema" in rules:
            try:
                jsonschema.Draft202012Validator(rules["schema"]).validate(value)
            except jsonschema.ValidationError:
                raise DomainError("Field response is invalid") from None
        if "pattern" in rules and not all(
            isinstance(v, str) and re.fullmatch(rules["pattern"], v)
            for v in (value if isinstance(value, list) else [value])
        ):
            raise DomainError("Field pattern mismatch")
        for low, high in [("min_length", "max_length"), ("min_items", "max_items")]:
            if (
                low in rules
                and len(value) < rules[low]
                or high in rules
                and len(value) > rules[high]
            ):
                raise DomainError("Field size mismatch")
        if (
            "minimum" in rules
            and value < rules["minimum"]
            or "maximum" in rules
            and value > rules["maximum"]
        ):
            raise DomainError("Field bounds mismatch")
        if "enum" in rules and value not in rules["enum"]:
            raise DomainError("Field value mismatch")
        if (
            rules.get("not_future")
            and date.fromisoformat(value) > datetime.now(timezone.utc).date()
        ):
            raise DomainError("Date is in the future")


def custom_input(session, record, scope, *, service_id=None, fresh=True):
    payload = record.custom_intake_data if scope == "APPOINTMENT" else record.custom_data
    if record.form_schema_id is None:
        if payload != {}:
            raise DomainError("Custom input needs a form version")
        return
    version = session.get(m.FormSchemas, (record.tenant_id, record.form_schema_id))
    if version is None:
        raise DomainError("Unknown form version")
    definition = session.get(m.FormDefinitions, (record.tenant_id, version.schema_key))
    if (
        definition.target_scope != scope
        or definition.service_id is not None
        and definition.service_id != service_id
    ):
        raise DomainError("Form scope mismatch")
    if version.status not in ("PUBLISHED", "RETIRED"):
        raise DomainError("Unpublished form version")
    if fresh:
        cfg = session.get(m.TenantConfig, record.tenant_id)
        selected = cfg.form_selection.get(scope)
        if scope == "APPOINTMENT":
            selected = cfg.form_selection.get("services", {}).get(str(service_id), selected)
        if (
            not cfg.enabled_modules.get("forms", False)
            or version.status != "PUBLISHED"
            or version.schema_key != selected
        ):
            raise DomainError("Use the selected published form")
    try:
        jsonschema.Draft202012Validator(version.definition).validate(payload)
    except jsonschema.ValidationError:
        raise DomainError("Form response is invalid") from None
