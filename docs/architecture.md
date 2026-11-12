# Architecture

## Project boundaries

OmniBook is developed as two separate projects and repositories:

| Project | Scope | Ownership |
| --- | --- | --- |
| OmniBook Engine | Backend, developed in this repository | Booking rules, PostgreSQL data, SQLAlchemy models, Alembic migrations, FastAPI endpoints, Pydantic contracts, authentication and RBAC |
| OmniBook | User interface, developed in a separate repository | Screens, navigation, forms, presentation, localization and HTTP communication with Engine |

OmniBook communicates with Engine through its HTTP API. Engine owns the OpenAPI contract and performs authoritative validation and authorization. UI validation improves the user experience; backend rules remain enforced for every request. Database credentials and database access belong to Engine.

The projects can release independently. Breaking HTTP contract changes require a new API version and a coordinated compatibility window. The API milestone includes HTTPX integration tests in Engine and contract checks in the UI. Frontend framework and repository setup are decided in the OmniBook project.

This boundary defines ownership. FastAPI endpoints and the UI are still implementation milestones; the current Engine package contains persistence and domain services.

## Persistence

SQLAlchemy models map the business entities. Alembic owns schema evolution, including PostgreSQL constraints, policies, triggers and functions. The initial revision packages frozen SQL assets because these features are not fully represented by ORM metadata. Python callers use SQLAlchemy engines, sessions and statements.

Global users can hold memberships in multiple tenants. Tenant-scoped entities use composite keys containing `tenant_id`, so related records cannot silently cross the tenant boundary. Membership roles govern administration, reception, provider activity and customer access.

## Business configuration

Each tenant configures terminology, branding, booking policy and optional modules. Field policies independently mark supported customer, provider and service attributes as required, optional or disabled. A field that is useful to one industry is not automatically required for another.

A resource represents staff or a business calendar. A staff resource has exactly one provider with the same tenant and identifier; a business calendar has none. `ResourceServices` connects resources to services and is the booking target. Forms have a scope, version and publication state, with optional service-specific selection.

## Booking lifecycle

The services layer validates permissions, configuration, field rules, forms and availability inside a tenant transaction. Booking copies duration, buffer, amount and currency into immutable historical facts. PostgreSQL derives the end and occupied-until timestamps from these facts.

Tenant coordination precedes resource and booking locks. Database checks enforce overlap and calendar rules against relevant rows, including rows hidden from the caller. A booking and its initial log commit atomically. Status changes append the next log; rescheduling links a replacement booking and preserves the original history.

Services refresh mapped state after obtaining the tenant write lock so earlier reads cannot supply stale booking prices or configuration. Reschedule authorization uses ownership of the original resource; holding a provider role elsewhere does not change a customer's cancellation authority.

Weekly schedules, breaks and dated exceptions combine into availability. Schedules may span midnight, and adjacent intervals may provide continuous coverage. Local rules use the tenant's IANA time zone; instants use time-zone-aware PostgreSQL types. Calendar edits cannot invalidate protected future bookings.

`WeeklySchedules.weekday` uses Saturday = 0, Sunday = 1, Monday = 2, Tuesday = 3, Wednesday = 4, Thursday = 5, Friday = 6. Convert a Python date with `(day.weekday() + 2) % 7`.

## Modules

- `auth`: username normalization, password hashing and membership-aware authentication.
- `db.models`: SQLAlchemy mappings and physical constraints represented in metadata.
- `db.session`: verified tenant transactions and write coordination.
- `domain`: field, amount and form validation.
- `services`: booking, status, calendar and record operations.
- `migration`: Alembic upgrades using a SQLAlchemy connection.
- `provisioning` and `cli`: administrative tenant and account setup.

The initial schema does not offer an automatic destructive downgrade. Use a reviewed forward migration or restore a verified backup when persistent booking history must be recovered.
