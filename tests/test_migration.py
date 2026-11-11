"""Verify the deployed schema and administrative transaction boundaries."""

import secrets
from pathlib import Path

import pytest
from sqlalchemy import inspect, select, text

from omnibook.auth import authenticate
from omnibook.db import models as m
from omnibook.db.session import transaction
from omnibook.domain import DomainError
from omnibook.migration import migration_config, upgrade
from omnibook.provisioning import provision_admin, provision_tenant


def test_packaged_migration_environment():
    config = migration_config()
    folder = Path(config.get_main_option("script_location"))
    assert (folder / "env.py").is_file()
    assert (folder / "versions" / "0001_initial.py").is_file()
    assert {p.name for p in (folder / "sql").glob("*.sql")} == {
        "schema.sql",
        "registry.sql",
        "invariants.sql",
        "domain_checks.sql",
        "commands.sql",
        "security.sql",
    }


def test_migration_idempotence_and_mapped_schema(engines):
    owner, _, _ = engines
    upgrade(owner)
    with owner.connect() as connection:
        assert (
            connection.scalar(text("SELECT version_num FROM omnibook_migrations.alembic_version"))
            == "0001"
        )
        deployed = inspect(connection)
        assert set(deployed.get_table_names(schema="omnibook")) == {
            t.name for t in m.Base.metadata.tables.values()
        }
        for table in m.Base.metadata.tables.values():
            columns = {c["name"]: c for c in deployed.get_columns(table.name, schema="omnibook")}
            assert set(columns) == set(table.columns.keys())
            assert deployed.get_pk_constraint(table.name, schema="omnibook")[
                "constrained_columns"
            ] == [c.name for c in table.primary_key]
            for column in table.columns:
                assert columns[column.name]["nullable"] == column.nullable
                assert columns[column.name]["type"].compile(
                    dialect=connection.dialect
                ) == column.type.compile(dialect=connection.dialect)


def test_runtime_refuses_owner_connection(db, admin):
    with pytest.raises(PermissionError, match="privileged"):
        with transaction(db["owner_engine"], admin):
            pass


def test_tenant_and_admin_provisioning_is_atomic(db):
    password = "Synthetic-" + secrets.token_urlsafe(24)
    owner = db["owner_engine"]
    tenant_id = provision_tenant(
        owner,
        name="Sample Business",
        timezone="UTC",
        industry_key="general",
        admin_username="sample_admin",
        admin_password=password,
    )
    principal = authenticate(db["engine"], tenant_id, "sample_admin", password)
    with transaction(db["engine"], principal) as session:
        assert session.get(m.TenantConfig, tenant_id).enabled_modules == {}
        assert session.get(m.Tenants, tenant_id).name == "Sample Business"
    user_id = provision_admin(owner, tenant_id=tenant_id, login="second_admin", password=password)
    assert authenticate(db["engine"], tenant_id, "second_admin", password).user_id == user_id
    with pytest.raises(DomainError, match="already registered"):
        provision_tenant(
            owner,
            name="Must Roll Back",
            timezone="UTC",
            industry_key="general",
            admin_username="sample_admin",
            admin_password=password,
        )
    with owner.connect() as connection:
        assert (
            connection.scalar(select(m.Tenants.id).where(m.Tenants.name == "Must Roll Back"))
            is None
        )
    assert authenticate(db["engine"], tenant_id, "sample_admin", password) == principal
