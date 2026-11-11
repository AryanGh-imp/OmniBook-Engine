# Architecture

## Persistence

SQLAlchemy models map the business entities. Alembic owns schema evolution, including PostgreSQL constraints, policies, triggers and functions. The initial revision packages frozen SQL assets because these features are not fully represented by ORM metadata. Python callers use SQLAlchemy engines, sessions and statements.

Global users can hold memberships in multiple tenants. Tenant-scoped entities use composite keys containing `tenant_id`, so related records cannot silently cross the tenant boundary. Membership roles govern administration, reception, provider activity and customer access.

## Business configuration

Each tenant configures terminology, branding, booking policy and optional modules. Field policies independently mark supported customer, provider and service attributes as required, optional or disabled. A field that is useful to one industry is not automatically required for another.

A resource represents staff or a business calendar. A staff resource has exactly one provider with the same tenant and identifier; a business calendar has none. `ResourceServices` connects resources to services and is the booking target. Forms have a scope, version and publication state, with optional service-specific selection.

## Booking lifecycle

The services layer validates permissions, configuration, field rules, forms and availability inside a tenant transaction. Booking copies duration, buffer, amount and currency into immutable historical facts. PostgreSQL derives the end and occupied-until timestamps from these facts.

Tenant coordination precedes resource and booking locks. Database checks enforce overlap and calendar rules against relevant rows, including rows hidden from the caller. A booking and its initial log commit atomically. Status changes append the next log; rescheduling links a replacement booking and preserves the original history.

Weekly schedules, breaks and dated exceptions combine into availability. Schedules may span midnight, and adjacent intervals may provide continuous coverage. Local rules use the tenant's IANA time zone; instants use time-zone-aware PostgreSQL types. Calendar edits cannot invalidate protected future bookings.

## Modules

- `auth`: username normalization, password hashing and membership-aware authentication.
- `db.models`: SQLAlchemy mappings and physical constraints represented in metadata.
- `db.session`: verified tenant transactions and write coordination.
- `domain`: field, amount and form validation.
- `services`: booking, status, calendar and record operations.
- `migration`: Alembic upgrades using a SQLAlchemy connection.
- `provisioning` and `cli`: administrative tenant and account setup.

The initial schema does not offer an automatic destructive downgrade. Use a reviewed forward migration or restore a verified backup when persistent booking history must be recovered.
