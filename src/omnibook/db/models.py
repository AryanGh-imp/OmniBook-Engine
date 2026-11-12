"""SQLAlchemy mappings for the multi-tenant booking domain."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Numeric,
    Sequence,
    Text,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Tenants(Base):
    __tablename__ = "Tenants"
    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_tenants_1"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_tenants_2"),
        CheckConstraint(
            "name IS NULL OR (length(btrim(name)) > 0 AND length(name) <= 2048)",
            name="ck_tenants_3",
        ),
        CheckConstraint(
            "timezone IS NULL OR (length(btrim(timezone)) > 0 AND length(timezone) <= 2048)",
            name="ck_tenants_4",
        ),
        CheckConstraint(
            "status IS NULL OR (length(btrim(status)) > 0 AND length(status) <= 2048)",
            name="ck_tenants_5",
        ),
        {"schema": "omnibook"},
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("tenants_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.tenants_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    timezone: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'ACTIVE'"))


class Users(Base):
    __tablename__ = "Users"
    __table_args__ = (
        UniqueConstraint("username", name="uq_users_1"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_users_1"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_users_2"),
        CheckConstraint(
            "username IS NULL OR (length(btrim(username)) > 0 AND length(username) <= 2048)",
            name="ck_users_3",
        ),
        CheckConstraint(
            "password_hash IS NULL OR (length(btrim(password_hash)) > 0 AND length(password_hash) <= 2048)",
            name="ck_users_4",
        ),
        CheckConstraint(
            "status IS NULL OR (length(btrim(status)) > 0 AND length(status) <= 2048)",
            name="ck_users_5",
        ),
        CheckConstraint("username ~ '^[a-z0-9][a-z0-9_.@+-]{2,127}$'", name="ck_users_6"),
        CheckConstraint(
            "password_hash LIKE '$argon2id$%' AND length(password_hash) <= 512", name="ck_users_7"
        ),
        {"schema": "omnibook"},
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("users_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.users_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    username: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'ACTIVE'"))


class Roles(Base):
    __tablename__ = "Roles"
    __table_args__ = (
        UniqueConstraint("code", name="uq_roles_1"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_roles_1"),
        CheckConstraint(
            "code IS NULL OR (length(btrim(code)) > 0 AND length(code) <= 2048)", name="ck_roles_2"
        ),
        CheckConstraint(
            "name IS NULL OR (length(btrim(name)) > 0 AND length(name) <= 2048)", name="ck_roles_3"
        ),
        {"schema": "omnibook"},
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("roles_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.roles_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    code: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)


class TenantMemberships(Base):
    __tablename__ = "TenantMemberships"
    __table_args__ = (
        UniqueConstraint("tenant_id", "user_id", name="uq_tenantmemberships_1"),
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_tenantmemberships_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["user_id"],
            ["omnibook.Users.id"],
            name="fk_tenantmemberships_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "supervisor_membership_id"],
            ["omnibook.TenantMemberships.tenant_id", "omnibook.TenantMemberships.id"],
            name="fk_tenantmemberships_3",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint(
            "supervisor_membership_id IS NULL OR supervisor_membership_id != id",
            name="ck_tenantmemberships_1",
        ),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_tenantmemberships_2"),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_tenantmemberships_3"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_tenantmemberships_4"),
        CheckConstraint("user_id IS NULL OR user_id > 0", name="ck_tenantmemberships_5"),
        CheckConstraint(
            "supervisor_membership_id IS NULL OR supervisor_membership_id > 0",
            name="ck_tenantmemberships_6",
        ),
        CheckConstraint(
            "status IS NULL OR (length(btrim(status)) > 0 AND length(status) <= 2048)",
            name="ck_tenantmemberships_7",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("tenantmemberships_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.tenantmemberships_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    supervisor_membership_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'ACTIVE'"))
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[TenantMemberships.tenant_id]", viewonly=True, lazy="raise"
    )
    user: Mapped["Users"] = relationship(
        "Users", foreign_keys="[TenantMemberships.user_id]", viewonly=True, lazy="raise"
    )
    supervisor: Mapped["TenantMemberships | None"] = relationship(
        "TenantMemberships",
        remote_side="[TenantMemberships.tenant_id, TenantMemberships.id]",
        foreign_keys="[TenantMemberships.tenant_id, TenantMemberships.supervisor_membership_id]",
        viewonly=True,
        lazy="raise",
    )


class MembershipRoles(Base):
    __tablename__ = "MembershipRoles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_membershiproles_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "membership_id"],
            ["omnibook.TenantMemberships.tenant_id", "omnibook.TenantMemberships.id"],
            name="fk_membershiproles_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["role_id"],
            ["omnibook.Roles.id"],
            name="fk_membershiproles_3",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_membershiproles_1"),
        CheckConstraint("membership_id IS NULL OR membership_id > 0", name="ck_membershiproles_2"),
        CheckConstraint("role_id IS NULL OR role_id > 0", name="ck_membershiproles_3"),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    membership_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    role_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[MembershipRoles.tenant_id]", viewonly=True, lazy="raise"
    )
    membership: Mapped["TenantMemberships"] = relationship(
        "TenantMemberships",
        foreign_keys="[MembershipRoles.tenant_id, MembershipRoles.membership_id]",
        viewonly=True,
        lazy="raise",
    )
    role: Mapped["Roles"] = relationship(
        "Roles", foreign_keys="[MembershipRoles.role_id]", viewonly=True, lazy="raise"
    )


class ServiceCategories(Base):
    __tablename__ = "ServiceCategories"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_servicecategories_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_servicecategories_1"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_servicecategories_2"),
        CheckConstraint(
            "name IS NULL OR (length(btrim(name)) > 0 AND length(name) <= 2048)",
            name="ck_servicecategories_3",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("servicecategories_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.servicecategories_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[ServiceCategories.tenant_id]", viewonly=True, lazy="raise"
    )


class Services(Base):
    __tablename__ = "Services"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_services_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "category_id"],
            ["omnibook.ServiceCategories.tenant_id", "omnibook.ServiceCategories.id"],
            name="fk_services_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("duration_minutes > 0", name="ck_services_1"),
        CheckConstraint("buffer_time_minutes >= 0", name="ck_services_2"),
        CheckConstraint("base_price >= 0", name="ck_services_3"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_services_4"),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_services_5"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_services_6"),
        CheckConstraint("category_id IS NULL OR category_id > 0", name="ck_services_7"),
        CheckConstraint(
            "base_price NOT IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)",
            name="ck_services_8",
        ),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_services_9"),
        CheckConstraint(
            "title IS NULL OR (length(btrim(title)) > 0 AND length(title) <= 2048)",
            name="ck_services_10",
        ),
        CheckConstraint(
            "description IS NULL OR (length(btrim(description)) > 0 AND length(description) <= 8192)",
            name="ck_services_11",
        ),
        CheckConstraint(
            "currency IS NULL OR (length(btrim(currency)) > 0 AND length(currency) <= 2048)",
            name="ck_services_12",
        ),
        CheckConstraint(
            "status IS NULL OR (length(btrim(status)) > 0 AND length(status) <= 2048)",
            name="ck_services_13",
        ),
        CheckConstraint("duration_minutes + buffer_time_minutes <= 10080", name="ck_services_14"),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("services_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.services_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    category_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_minutes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    buffer_time_minutes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    base_price: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'ACTIVE'"))
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[Services.tenant_id]", viewonly=True, lazy="raise"
    )
    category: Mapped["ServiceCategories | None"] = relationship(
        "ServiceCategories",
        foreign_keys="[Services.tenant_id, Services.category_id]",
        viewonly=True,
        lazy="raise",
    )


class BookingResources(Base):
    __tablename__ = "BookingResources"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_bookingresources_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("kind IN ('STAFF', 'BUSINESS_CALENDAR')", name="ck_bookingresources_1"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_bookingresources_2"),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_bookingresources_3"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_bookingresources_4"),
        CheckConstraint(
            "name IS NULL OR (length(btrim(name)) > 0 AND length(name) <= 2048)",
            name="ck_bookingresources_5",
        ),
        CheckConstraint(
            "kind IS NULL OR (length(btrim(kind)) > 0 AND length(kind) <= 2048)",
            name="ck_bookingresources_6",
        ),
        CheckConstraint(
            "status IS NULL OR (length(btrim(status)) > 0 AND length(status) <= 2048)",
            name="ck_bookingresources_7",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("bookingresources_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.bookingresources_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'ACTIVE'"))
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[BookingResources.tenant_id]", viewonly=True, lazy="raise"
    )


class ResourceServices(Base):
    __tablename__ = "ResourceServices"
    __table_args__ = (
        UniqueConstraint("tenant_id", "resource_id", "service_id", name="uq_resourceservices_1"),
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_resourceservices_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "resource_id"],
            ["omnibook.BookingResources.tenant_id", "omnibook.BookingResources.id"],
            name="fk_resourceservices_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "service_id"],
            ["omnibook.Services.tenant_id", "omnibook.Services.id"],
            name="fk_resourceservices_3",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_resourceservices_1"),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_resourceservices_2"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_resourceservices_3"),
        CheckConstraint("resource_id IS NULL OR resource_id > 0", name="ck_resourceservices_4"),
        CheckConstraint("service_id IS NULL OR service_id > 0", name="ck_resourceservices_5"),
        CheckConstraint(
            "status IS NULL OR (length(btrim(status)) > 0 AND length(status) <= 2048)",
            name="ck_resourceservices_6",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("resourceservices_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.resourceservices_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    resource_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    service_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'ACTIVE'"))
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[ResourceServices.tenant_id]", viewonly=True, lazy="raise"
    )
    resource: Mapped["BookingResources"] = relationship(
        "BookingResources",
        foreign_keys="[ResourceServices.tenant_id, ResourceServices.resource_id]",
        viewonly=True,
        lazy="raise",
    )
    service: Mapped["Services"] = relationship(
        "Services",
        foreign_keys="[ResourceServices.tenant_id, ResourceServices.service_id]",
        viewonly=True,
        lazy="raise",
    )


class FormDefinitions(Base):
    __tablename__ = "FormDefinitions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_formdefinitions_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "service_id"],
            ["omnibook.Services.tenant_id", "omnibook.Services.id"],
            name="fk_formdefinitions_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint(
            "target_scope IN ('CUSTOMER', 'PROVIDER', 'APPOINTMENT')", name="ck_formdefinitions_1"
        ),
        CheckConstraint(
            "service_id IS NULL OR target_scope = 'APPOINTMENT'", name="ck_formdefinitions_2"
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_formdefinitions_3"),
        CheckConstraint("service_id IS NULL OR service_id > 0", name="ck_formdefinitions_4"),
        CheckConstraint(
            "schema_key IS NULL OR (length(btrim(schema_key)) > 0 AND length(schema_key) <= 2048)",
            name="ck_formdefinitions_5",
        ),
        CheckConstraint(
            "target_scope IS NULL OR (length(btrim(target_scope)) > 0 AND length(target_scope) <= 2048)",
            name="ck_formdefinitions_6",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    schema_key: Mapped[str] = mapped_column(
        Text, primary_key=True, autoincrement=False, nullable=False
    )
    target_scope: Mapped[str] = mapped_column(Text, nullable=False)
    service_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[FormDefinitions.tenant_id]", viewonly=True, lazy="raise"
    )
    service: Mapped["Services | None"] = relationship(
        "Services",
        foreign_keys="[FormDefinitions.tenant_id, FormDefinitions.service_id]",
        viewonly=True,
        lazy="raise",
    )


class FormSchemas(Base):
    __tablename__ = "FormSchemas"
    __table_args__ = (
        UniqueConstraint("tenant_id", "schema_key", "version", name="uq_formschemas_1"),
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_formschemas_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "schema_key"],
            ["omnibook.FormDefinitions.tenant_id", "omnibook.FormDefinitions.schema_key"],
            name="fk_formschemas_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("version > 0", name="ck_formschemas_1"),
        CheckConstraint("status IN ('DRAFT', 'PUBLISHED', 'RETIRED')", name="ck_formschemas_2"),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_formschemas_3"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_formschemas_4"),
        CheckConstraint(
            "schema_key IS NULL OR (length(btrim(schema_key)) > 0 AND length(schema_key) <= 2048)",
            name="ck_formschemas_5",
        ),
        CheckConstraint(
            "jsonb_typeof(definition) = 'object' AND octet_length(definition::text) <= 262144",
            name="ck_formschemas_6",
        ),
        CheckConstraint(
            "status IS NULL OR (length(btrim(status)) > 0 AND length(status) <= 2048)",
            name="ck_formschemas_7",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("formschemas_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.formschemas_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    schema_key: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(BigInteger, nullable=False)
    definition: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'DRAFT'"))
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[FormSchemas.tenant_id]", viewonly=True, lazy="raise"
    )
    form_family: Mapped["FormDefinitions"] = relationship(
        "FormDefinitions",
        foreign_keys="[FormSchemas.tenant_id, FormSchemas.schema_key]",
        viewonly=True,
        lazy="raise",
    )


class Customers(Base):
    __tablename__ = "Customers"
    __table_args__ = (
        UniqueConstraint("tenant_id", "membership_code", name="uq_customers_1"),
        UniqueConstraint("tenant_id", "membership_id", name="uq_customers_2"),
        UniqueConstraint("tenant_id", "national_id", name="uq_customers_3"),
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_customers_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "membership_id"],
            ["omnibook.TenantMemberships.tenant_id", "omnibook.TenantMemberships.id"],
            name="fk_customers_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "form_schema_id"],
            ["omnibook.FormSchemas.tenant_id", "omnibook.FormSchemas.id"],
            name="fk_customers_3",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_customers_1"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_customers_2"),
        CheckConstraint("membership_id IS NULL OR membership_id > 0", name="ck_customers_3"),
        CheckConstraint("form_schema_id IS NULL OR form_schema_id > 0", name="ck_customers_4"),
        CheckConstraint(
            "membership_code IS NULL OR (length(btrim(membership_code)) > 0 AND length(membership_code) <= 2048)",
            name="ck_customers_5",
        ),
        CheckConstraint("isfinite(registered_at)", name="ck_customers_6"),
        CheckConstraint(
            "first_name IS NULL OR (length(btrim(first_name)) > 0 AND length(first_name) <= 2048)",
            name="ck_customers_7",
        ),
        CheckConstraint(
            "last_name IS NULL OR (length(btrim(last_name)) > 0 AND length(last_name) <= 2048)",
            name="ck_customers_8",
        ),
        CheckConstraint(
            "national_id IS NULL OR (length(btrim(national_id)) > 0 AND length(national_id) <= 2048)",
            name="ck_customers_9",
        ),
        CheckConstraint(
            "jsonb_typeof(custom_data) = 'object' AND octet_length(custom_data::text) <= 262144",
            name="ck_customers_10",
        ),
        CheckConstraint("isfinite(birth_date)", name="ck_customers_finite_clock"),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("customers_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.customers_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    membership_code: Mapped[str] = mapped_column(Text, nullable=False)
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("clock_timestamp()")
    )
    membership_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    first_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    national_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    form_schema_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    custom_data: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[Customers.tenant_id]", viewonly=True, lazy="raise"
    )
    membership: Mapped["TenantMemberships | None"] = relationship(
        "TenantMemberships",
        foreign_keys="[Customers.tenant_id, Customers.membership_id]",
        viewonly=True,
        lazy="raise",
    )
    form_version: Mapped["FormSchemas | None"] = relationship(
        "FormSchemas",
        foreign_keys="[Customers.tenant_id, Customers.form_schema_id]",
        viewonly=True,
        lazy="raise",
    )


class Providers(Base):
    __tablename__ = "Providers"
    __table_args__ = (
        UniqueConstraint("tenant_id", "personnel_code", name="uq_providers_1"),
        UniqueConstraint("tenant_id", "membership_id", name="uq_providers_2"),
        UniqueConstraint("tenant_id", "national_id", name="uq_providers_3"),
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_providers_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "id"],
            ["omnibook.BookingResources.tenant_id", "omnibook.BookingResources.id"],
            name="fk_providers_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "membership_id"],
            ["omnibook.TenantMemberships.tenant_id", "omnibook.TenantMemberships.id"],
            name="fk_providers_3",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "form_schema_id"],
            ["omnibook.FormSchemas.tenant_id", "omnibook.FormSchemas.id"],
            name="fk_providers_4",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_providers_1"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_providers_2"),
        CheckConstraint("membership_id IS NULL OR membership_id > 0", name="ck_providers_3"),
        CheckConstraint("form_schema_id IS NULL OR form_schema_id > 0", name="ck_providers_4"),
        CheckConstraint(
            "personnel_code IS NULL OR (length(btrim(personnel_code)) > 0 AND length(personnel_code) <= 2048)",
            name="ck_providers_5",
        ),
        CheckConstraint(
            "first_name IS NULL OR (length(btrim(first_name)) > 0 AND length(first_name) <= 2048)",
            name="ck_providers_6",
        ),
        CheckConstraint(
            "last_name IS NULL OR (length(btrim(last_name)) > 0 AND length(last_name) <= 2048)",
            name="ck_providers_7",
        ),
        CheckConstraint(
            "national_id IS NULL OR (length(btrim(national_id)) > 0 AND length(national_id) <= 2048)",
            name="ck_providers_8",
        ),
        CheckConstraint(
            "job_title IS NULL OR (length(btrim(job_title)) > 0 AND length(job_title) <= 2048)",
            name="ck_providers_9",
        ),
        CheckConstraint(
            "calendar_color IS NULL OR (length(btrim(calendar_color)) > 0 AND length(calendar_color) <= 2048)",
            name="ck_providers_10",
        ),
        CheckConstraint(
            "jsonb_typeof(custom_data) = 'object' AND octet_length(custom_data::text) <= 262144",
            name="ck_providers_11",
        ),
        CheckConstraint("isfinite(birth_date)", name="ck_providers_finite_clock"),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    personnel_code: Mapped[str] = mapped_column(Text, nullable=False)
    membership_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    first_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    national_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    job_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    calendar_color: Mapped[str | None] = mapped_column(Text, nullable=True)
    form_schema_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    custom_data: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[Providers.tenant_id]", viewonly=True, lazy="raise"
    )
    shared_parent: Mapped["BookingResources"] = relationship(
        "BookingResources",
        foreign_keys="[Providers.tenant_id, Providers.id]",
        viewonly=True,
        lazy="raise",
    )
    membership: Mapped["TenantMemberships | None"] = relationship(
        "TenantMemberships",
        foreign_keys="[Providers.tenant_id, Providers.membership_id]",
        viewonly=True,
        lazy="raise",
    )
    form_version: Mapped["FormSchemas | None"] = relationship(
        "FormSchemas",
        foreign_keys="[Providers.tenant_id, Providers.form_schema_id]",
        viewonly=True,
        lazy="raise",
    )


class CustomerPhones(Base):
    __tablename__ = "CustomerPhones"
    __table_args__ = (
        UniqueConstraint("tenant_id", "customer_id", "phone_number", name="uq_customerphones_1"),
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_customerphones_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "customer_id"],
            ["omnibook.Customers.tenant_id", "omnibook.Customers.id"],
            name="fk_customerphones_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_customerphones_1"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_customerphones_2"),
        CheckConstraint("customer_id IS NULL OR customer_id > 0", name="ck_customerphones_3"),
        CheckConstraint(
            "phone_number IS NULL OR (length(btrim(phone_number)) > 0 AND length(phone_number) <= 2048)",
            name="ck_customerphones_4",
        ),
        CheckConstraint(
            "label IS NULL OR (length(btrim(label)) > 0 AND length(label) <= 2048)",
            name="ck_customerphones_5",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("customerphones_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.customerphones_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    customer_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    phone_number: Mapped[str] = mapped_column(Text, nullable=False)
    label: Mapped[str | None] = mapped_column(Text, nullable=True)
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[CustomerPhones.tenant_id]", viewonly=True, lazy="raise"
    )
    customer: Mapped["Customers"] = relationship(
        "Customers",
        foreign_keys="[CustomerPhones.tenant_id, CustomerPhones.customer_id]",
        viewonly=True,
        lazy="raise",
    )


class CustomerAddresses(Base):
    __tablename__ = "CustomerAddresses"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_customeraddresses_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "customer_id"],
            ["omnibook.Customers.tenant_id", "omnibook.Customers.id"],
            name="fk_customeraddresses_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_customeraddresses_1"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_customeraddresses_2"),
        CheckConstraint("customer_id IS NULL OR customer_id > 0", name="ck_customeraddresses_3"),
        CheckConstraint(
            "province IS NULL OR (length(btrim(province)) > 0 AND length(province) <= 2048)",
            name="ck_customeraddresses_4",
        ),
        CheckConstraint(
            "city IS NULL OR (length(btrim(city)) > 0 AND length(city) <= 2048)",
            name="ck_customeraddresses_5",
        ),
        CheckConstraint(
            "street IS NULL OR (length(btrim(street)) > 0 AND length(street) <= 2048)",
            name="ck_customeraddresses_6",
        ),
        CheckConstraint(
            "building_number IS NULL OR (length(btrim(building_number)) > 0 AND length(building_number) <= 2048)",
            name="ck_customeraddresses_7",
        ),
        CheckConstraint(
            "postal_code IS NULL OR (length(btrim(postal_code)) > 0 AND length(postal_code) <= 2048)",
            name="ck_customeraddresses_8",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("customeraddresses_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.customeraddresses_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    customer_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    province: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(Text, nullable=True)
    street: Mapped[str | None] = mapped_column(Text, nullable=True)
    building_number: Mapped[str | None] = mapped_column(Text, nullable=True)
    postal_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[CustomerAddresses.tenant_id]", viewonly=True, lazy="raise"
    )
    customer: Mapped["Customers"] = relationship(
        "Customers",
        foreign_keys="[CustomerAddresses.tenant_id, CustomerAddresses.customer_id]",
        viewonly=True,
        lazy="raise",
    )


class ProviderPhones(Base):
    __tablename__ = "ProviderPhones"
    __table_args__ = (
        UniqueConstraint("tenant_id", "provider_id", "phone_number", name="uq_providerphones_1"),
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_providerphones_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "provider_id"],
            ["omnibook.Providers.tenant_id", "omnibook.Providers.id"],
            name="fk_providerphones_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_providerphones_1"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_providerphones_2"),
        CheckConstraint("provider_id IS NULL OR provider_id > 0", name="ck_providerphones_3"),
        CheckConstraint(
            "phone_number IS NULL OR (length(btrim(phone_number)) > 0 AND length(phone_number) <= 2048)",
            name="ck_providerphones_4",
        ),
        CheckConstraint(
            "label IS NULL OR (length(btrim(label)) > 0 AND length(label) <= 2048)",
            name="ck_providerphones_5",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("providerphones_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.providerphones_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    provider_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    phone_number: Mapped[str] = mapped_column(Text, nullable=False)
    label: Mapped[str | None] = mapped_column(Text, nullable=True)
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[ProviderPhones.tenant_id]", viewonly=True, lazy="raise"
    )
    provider: Mapped["Providers"] = relationship(
        "Providers",
        foreign_keys="[ProviderPhones.tenant_id, ProviderPhones.provider_id]",
        viewonly=True,
        lazy="raise",
    )


class WeeklySchedules(Base):
    __tablename__ = "WeeklySchedules"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_weeklyschedules_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "resource_id"],
            ["omnibook.BookingResources.tenant_id", "omnibook.BookingResources.id"],
            name="fk_weeklyschedules_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_weeklyschedules_1"),
        CheckConstraint("start_time != end_time", name="ck_weeklyschedules_2"),
        CheckConstraint(
            "valid_until IS NULL OR valid_from <= valid_until", name="ck_weeklyschedules_3"
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_weeklyschedules_4"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_weeklyschedules_5"),
        CheckConstraint("resource_id IS NULL OR resource_id > 0", name="ck_weeklyschedules_6"),
        CheckConstraint(
            "isfinite(valid_from) AND (valid_until IS NULL OR isfinite(valid_until)) AND start_time < time '24:00' AND end_time < time '24:00'",
            name="ck_weeklyschedules_finite_clock",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("weeklyschedules_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.weeklyschedules_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    resource_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    weekday: Mapped[int] = mapped_column(BigInteger, nullable=False)
    start_time: Mapped[time] = mapped_column(Time(timezone=False), nullable=False)
    end_time: Mapped[time] = mapped_column(Time(timezone=False), nullable=False)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[WeeklySchedules.tenant_id]", viewonly=True, lazy="raise"
    )
    resource: Mapped["BookingResources"] = relationship(
        "BookingResources",
        foreign_keys="[WeeklySchedules.tenant_id, WeeklySchedules.resource_id]",
        viewonly=True,
        lazy="raise",
    )


class ScheduleBreaks(Base):
    __tablename__ = "ScheduleBreaks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_schedulebreaks_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "schedule_id"],
            ["omnibook.WeeklySchedules.tenant_id", "omnibook.WeeklySchedules.id"],
            name="fk_schedulebreaks_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("start_time != end_time", name="ck_schedulebreaks_1"),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_schedulebreaks_2"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_schedulebreaks_3"),
        CheckConstraint("schedule_id IS NULL OR schedule_id > 0", name="ck_schedulebreaks_4"),
        CheckConstraint(
            "start_time < time '24:00' AND end_time < time '24:00'",
            name="ck_schedulebreaks_finite_clock",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("schedulebreaks_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.schedulebreaks_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    schedule_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    start_time: Mapped[time] = mapped_column(Time(timezone=False), nullable=False)
    end_time: Mapped[time] = mapped_column(Time(timezone=False), nullable=False)
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[ScheduleBreaks.tenant_id]", viewonly=True, lazy="raise"
    )
    schedule: Mapped["WeeklySchedules"] = relationship(
        "WeeklySchedules",
        foreign_keys="[ScheduleBreaks.tenant_id, ScheduleBreaks.schedule_id]",
        viewonly=True,
        lazy="raise",
    )


class ScheduleExceptions(Base):
    __tablename__ = "ScheduleExceptions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_scheduleexceptions_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "resource_id"],
            ["omnibook.BookingResources.tenant_id", "omnibook.BookingResources.id"],
            name="fk_scheduleexceptions_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("start_at < end_at", name="ck_scheduleexceptions_1"),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_scheduleexceptions_2"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_scheduleexceptions_3"),
        CheckConstraint("resource_id IS NULL OR resource_id > 0", name="ck_scheduleexceptions_4"),
        CheckConstraint("isfinite(start_at)", name="ck_scheduleexceptions_5"),
        CheckConstraint("isfinite(end_at)", name="ck_scheduleexceptions_6"),
        CheckConstraint(
            "reason IS NULL OR (length(btrim(reason)) > 0 AND length(reason) <= 2048)",
            name="ck_scheduleexceptions_7",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("scheduleexceptions_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.scheduleexceptions_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    resource_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[ScheduleExceptions.tenant_id]", viewonly=True, lazy="raise"
    )
    resource: Mapped["BookingResources | None"] = relationship(
        "BookingResources",
        foreign_keys="[ScheduleExceptions.tenant_id, ScheduleExceptions.resource_id]",
        viewonly=True,
        lazy="raise",
    )


class Appointments(Base):
    __tablename__ = "Appointments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "tracking_code", name="uq_appointments_1"),
        UniqueConstraint("tenant_id", "replaces_appointment_id", name="uq_appointments_2"),
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_appointments_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "customer_id"],
            ["omnibook.Customers.tenant_id", "omnibook.Customers.id"],
            name="fk_appointments_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "resource_service_id"],
            ["omnibook.ResourceServices.tenant_id", "omnibook.ResourceServices.id"],
            name="fk_appointments_3",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "form_schema_id"],
            ["omnibook.FormSchemas.tenant_id", "omnibook.FormSchemas.id"],
            name="fk_appointments_4",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "replaces_appointment_id"],
            ["omnibook.Appointments.tenant_id", "omnibook.Appointments.id"],
            name="fk_appointments_5",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("duration_at_booking > 0", name="ck_appointments_1"),
        CheckConstraint("buffer_at_booking >= 0", name="ck_appointments_2"),
        CheckConstraint("amount_at_booking >= 0", name="ck_appointments_3"),
        CheckConstraint(
            "status IN ('PENDING', 'CONFIRMED', 'COMPLETED', 'NO_SHOW', 'CANCELLED_BY_CUSTOMER', 'CANCELLED_BY_PROVIDER')",
            name="ck_appointments_4",
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_appointments_5"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_appointments_6"),
        CheckConstraint("customer_id IS NULL OR customer_id > 0", name="ck_appointments_7"),
        CheckConstraint(
            "resource_service_id IS NULL OR resource_service_id > 0", name="ck_appointments_8"
        ),
        CheckConstraint("form_schema_id IS NULL OR form_schema_id > 0", name="ck_appointments_9"),
        CheckConstraint(
            "replaces_appointment_id IS NULL OR replaces_appointment_id != id",
            name="ck_appointments_10",
        ),
        CheckConstraint(
            "amount_at_booking NOT IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)",
            name="ck_appointments_11",
        ),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_appointments_12"),
        CheckConstraint(
            "tracking_code IS NULL OR (length(btrim(tracking_code)) > 0 AND length(tracking_code) <= 2048)",
            name="ck_appointments_13",
        ),
        CheckConstraint("isfinite(start_at)", name="ck_appointments_14"),
        CheckConstraint(
            "currency IS NULL OR (length(btrim(currency)) > 0 AND length(currency) <= 2048)",
            name="ck_appointments_15",
        ),
        CheckConstraint(
            "status IS NULL OR (length(btrim(status)) > 0 AND length(status) <= 2048)",
            name="ck_appointments_16",
        ),
        CheckConstraint(
            "jsonb_typeof(custom_intake_data) = 'object' AND octet_length(custom_intake_data::text) <= 262144",
            name="ck_appointments_17",
        ),
        CheckConstraint(
            "duration_at_booking + buffer_at_booking <= 10080", name="ck_appointments_18"
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("appointments_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.appointments_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    tracking_code: Mapped[str] = mapped_column(Text, nullable=False)
    customer_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    resource_service_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_at_booking: Mapped[int] = mapped_column(BigInteger, nullable=False)
    buffer_at_booking: Mapped[int] = mapped_column(BigInteger, nullable=False)
    amount_at_booking: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'PENDING'"))
    form_schema_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    custom_intake_data: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    replaces_appointment_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[Appointments.tenant_id]", viewonly=True, lazy="raise"
    )
    customer: Mapped["Customers"] = relationship(
        "Customers",
        foreign_keys="[Appointments.tenant_id, Appointments.customer_id]",
        viewonly=True,
        lazy="raise",
    )
    qualification: Mapped["ResourceServices"] = relationship(
        "ResourceServices",
        foreign_keys="[Appointments.tenant_id, Appointments.resource_service_id]",
        viewonly=True,
        lazy="raise",
    )
    form_version: Mapped["FormSchemas | None"] = relationship(
        "FormSchemas",
        foreign_keys="[Appointments.tenant_id, Appointments.form_schema_id]",
        viewonly=True,
        lazy="raise",
    )
    predecessor: Mapped["Appointments | None"] = relationship(
        "Appointments",
        remote_side="[Appointments.tenant_id, Appointments.id]",
        foreign_keys="[Appointments.tenant_id, Appointments.replaces_appointment_id]",
        viewonly=True,
        lazy="raise",
    )

    @hybrid_property
    def end_at(self) -> datetime:
        return self.start_at + timedelta(minutes=self.duration_at_booking)

    @end_at.inplace.expression
    @classmethod
    def _end_at_expression(cls):
        return cls.start_at + cls.duration_at_booking * text("interval '1 minute'")

    @hybrid_property
    def occupied_until(self) -> datetime:
        return self.end_at + timedelta(minutes=self.buffer_at_booking)

    @occupied_until.inplace.expression
    @classmethod
    def _occupied_expression(cls):
        return cls.start_at + (cls.duration_at_booking + cls.buffer_at_booking) * text(
            "interval '1 minute'"
        )


class AppointmentLogs(Base):
    __tablename__ = "AppointmentLogs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "appointment_id", "sequence_no", name="uq_appointmentlogs_1"),
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_appointmentlogs_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "appointment_id"],
            ["omnibook.Appointments.tenant_id", "omnibook.Appointments.id"],
            name="fk_appointmentlogs_2",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "actor_user_id"],
            ["omnibook.TenantMemberships.tenant_id", "omnibook.TenantMemberships.user_id"],
            name="fk_appointmentlogs_3",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("actor_kind IN ('HUMAN', 'SYSTEM')", name="ck_appointmentlogs_1"),
        CheckConstraint(
            "(actor_kind = 'HUMAN' AND actor_user_id IS NOT NULL) OR (actor_kind = 'SYSTEM' AND actor_user_id IS NULL)",
            name="ck_appointmentlogs_2",
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_appointmentlogs_3"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_appointmentlogs_4"),
        CheckConstraint(
            "appointment_id IS NULL OR appointment_id > 0", name="ck_appointmentlogs_5"
        ),
        CheckConstraint("actor_user_id IS NULL OR actor_user_id > 0", name="ck_appointmentlogs_6"),
        CheckConstraint(
            "to_status IN ('PENDING', 'CONFIRMED', 'COMPLETED', 'NO_SHOW', 'CANCELLED_BY_CUSTOMER', 'CANCELLED_BY_PROVIDER')",
            name="ck_appointmentlogs_7",
        ),
        CheckConstraint(
            "from_status IS NULL OR from_status IN ('PENDING', 'CONFIRMED', 'COMPLETED', 'NO_SHOW', 'CANCELLED_BY_CUSTOMER', 'CANCELLED_BY_PROVIDER')",
            name="ck_appointmentlogs_8",
        ),
        CheckConstraint("sequence_no > 0", name="ck_appointmentlogs_9"),
        CheckConstraint("isfinite(changed_at)", name="ck_appointmentlogs_10"),
        CheckConstraint(
            "from_status IS NULL OR (length(btrim(from_status)) > 0 AND length(from_status) <= 2048)",
            name="ck_appointmentlogs_11",
        ),
        CheckConstraint(
            "to_status IS NULL OR (length(btrim(to_status)) > 0 AND length(to_status) <= 2048)",
            name="ck_appointmentlogs_12",
        ),
        CheckConstraint(
            "actor_kind IS NULL OR (length(btrim(actor_kind)) > 0 AND length(actor_kind) <= 2048)",
            name="ck_appointmentlogs_13",
        ),
        CheckConstraint(
            "reason IS NULL OR (length(btrim(reason)) > 0 AND length(reason) <= 2048)",
            name="ck_appointmentlogs_14",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("appointmentlogs_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.appointmentlogs_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    appointment_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sequence_no: Mapped[int] = mapped_column(BigInteger, nullable=False)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("clock_timestamp()")
    )
    from_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    to_status: Mapped[str] = mapped_column(Text, nullable=False)
    actor_kind: Mapped[str] = mapped_column(Text, nullable=False)
    actor_user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[AppointmentLogs.tenant_id]", viewonly=True, lazy="raise"
    )
    appointment: Mapped["Appointments"] = relationship(
        "Appointments",
        foreign_keys="[AppointmentLogs.tenant_id, AppointmentLogs.appointment_id]",
        viewonly=True,
        lazy="raise",
    )
    actor_membership: Mapped["TenantMemberships | None"] = relationship(
        "TenantMemberships",
        foreign_keys="[AppointmentLogs.tenant_id, AppointmentLogs.actor_user_id]",
        viewonly=True,
        lazy="raise",
    )


class TenantConfig(Base):
    __tablename__ = "TenantConfig"
    __table_args__ = (
        ForeignKeyConstraint(
            ["id"],
            ["omnibook.Tenants.id"],
            name="fk_tenantconfig_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("id IS NULL OR id > 0", name="ck_tenantconfig_1"),
        CheckConstraint(
            "industry_key IS NULL OR (length(btrim(industry_key)) > 0 AND length(industry_key) <= 2048)",
            name="ck_tenantconfig_2",
        ),
        CheckConstraint(
            "jsonb_typeof(enabled_modules) = 'object' AND octet_length(enabled_modules::text) <= 262144",
            name="ck_tenantconfig_3",
        ),
        CheckConstraint(
            "jsonb_typeof(branding) = 'object' AND octet_length(branding::text) <= 262144",
            name="ck_tenantconfig_4",
        ),
        CheckConstraint(
            "jsonb_typeof(terminology) = 'object' AND octet_length(terminology::text) <= 262144",
            name="ck_tenantconfig_5",
        ),
        CheckConstraint(
            "jsonb_typeof(booking_policy) = 'object' AND octet_length(booking_policy::text) <= 262144",
            name="ck_tenantconfig_6",
        ),
        CheckConstraint(
            "jsonb_typeof(form_selection) = 'object' AND octet_length(form_selection::text) <= 262144",
            name="ck_tenantconfig_7",
        ),
        {"schema": "omnibook"},
    )
    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    industry_key: Mapped[str] = mapped_column(Text, nullable=False)
    enabled_modules: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    branding: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    terminology: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    booking_policy: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    form_selection: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    shared_parent: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[TenantConfig.id]", viewonly=True, lazy="raise"
    )


class FieldPolicies(Base):
    __tablename__ = "FieldPolicies"
    __table_args__ = (
        UniqueConstraint("tenant_id", "target_scope", "field_key", name="uq_fieldpolicies_1"),
        ForeignKeyConstraint(
            ["tenant_id"],
            ["omnibook.Tenants.id"],
            name="fk_fieldpolicies_1",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("mode IN ('DISABLED', 'OPTIONAL', 'REQUIRED')", name="ck_fieldpolicies_1"),
        CheckConstraint(
            "target_scope IN ('CUSTOMER', 'PROVIDER', 'SERVICE', 'APPOINTMENT')",
            name="ck_fieldpolicies_2",
        ),
        CheckConstraint("tenant_id IS NULL OR tenant_id > 0", name="ck_fieldpolicies_3"),
        CheckConstraint("id IS NULL OR id > 0", name="ck_fieldpolicies_4"),
        CheckConstraint(
            "target_scope IS NULL OR (length(btrim(target_scope)) > 0 AND length(target_scope) <= 2048)",
            name="ck_fieldpolicies_5",
        ),
        CheckConstraint(
            "field_key IS NULL OR (length(btrim(field_key)) > 0 AND length(field_key) <= 2048)",
            name="ck_fieldpolicies_6",
        ),
        CheckConstraint(
            "mode IS NULL OR (length(btrim(mode)) > 0 AND length(mode) <= 2048)",
            name="ck_fieldpolicies_7",
        ),
        CheckConstraint(
            "jsonb_typeof(validation_rules) = 'object' AND octet_length(validation_rules::text) <= 262144",
            name="ck_fieldpolicies_8",
        ),
        {"schema": "omnibook"},
    )
    tenant_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False, nullable=False
    )
    id: Mapped[int] = mapped_column(
        BigInteger,
        Sequence("fieldpolicies_id_seq", schema="omnibook"),
        server_default=text("nextval('omnibook.fieldpolicies_id_seq'::regclass)"),
        primary_key=True,
        autoincrement=False,
        nullable=False,
    )
    target_scope: Mapped[str] = mapped_column(Text, nullable=False)
    field_key: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    validation_rules: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    tenant: Mapped["Tenants"] = relationship(
        "Tenants", foreign_keys="[FieldPolicies.tenant_id]", viewonly=True, lazy="raise"
    )


# Query indexes are separate from business candidate keys.
Index(
    "ix_appointment_resource_time",
    Appointments.tenant_id,
    Appointments.resource_service_id,
    Appointments.start_at,
)
Index(
    "ix_appointment_customer_active",
    Appointments.tenant_id,
    Appointments.customer_id,
    postgresql_where=text("status IN ('PENDING','CONFIRMED')"),
)
Index(
    "ix_schedules_resource_day",
    WeeklySchedules.tenant_id,
    WeeklySchedules.resource_id,
    WeeklySchedules.weekday,
)
Index(
    "ix_exceptions_resource_time",
    ScheduleExceptions.tenant_id,
    ScheduleExceptions.resource_id,
    ScheduleExceptions.start_at,
)
Index("ix_membership_user", TenantMemberships.user_id, TenantMemberships.tenant_id)
Index(
    "ix_logs_time",
    AppointmentLogs.tenant_id,
    AppointmentLogs.appointment_id,
    AppointmentLogs.sequence_no,
)
