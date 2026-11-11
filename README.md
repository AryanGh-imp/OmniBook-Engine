# OmniBook Engine

A configurable booking engine for PostgreSQL, implemented with SQLAlchemy 2.0. It supports isolated business tenants, staff or shared calendars, optional customer fields, versioned forms, and atomic booking history.

This repository develops **OmniBook Engine**, the backend. **OmniBook** is the separate UI project and communicates with Engine through its HTTP API. See [project boundaries](docs/architecture.md#project-boundaries) for ownership and API compatibility.

The current package provides the persistence and domain layer. The backend will use FastAPI and Pydantic, with JWT authentication and RBAC. Docker, Docker Compose, GitHub Actions and Nginx are selected for deployment. See the authoritative [technology stack](docs/technology-stack.md) for responsibilities and implementation status.

## Requirements and installation

Use Python 3.12 or later and PostgreSQL 17 with the `btree_gist` extension available.

```sh
uv sync --extra dev
```

Install uv before running the development commands. The build backend is **Hatchling**. SQLAlchemy manages Python database access; psycopg 3 is its PostgreSQL driver. Application code does not open driver connections directly.

## Database setup

Create a database, then have a database administrator run `scripts/bootstrap_roles.sql` against it. The script creates two restricted group roles:

- `omnibook_owner`: owns the schema and is granted only to a dedicated migration login.
- `omnibook_app`: receives runtime permissions and is granted only to a dedicated runtime login.

Create separate login roles with SCRAM passwords through your database administration tooling. Do not grant the runtime login ownership, superuser privileges, `BYPASSRLS`, or membership in `omnibook_owner`. The migration login must be able to `SET ROLE omnibook_owner`. Install `btree_gist` as an administrator if the migration login cannot create it.

Set `OMNIBOOK_MIGRATION_URL` and `OMNIBOOK_DATABASE_URL` in the process environment. `.env.example` illustrates the URL format; the package does not automatically load `.env` files. Remote connections require `sslmode=verify-full` and a trusted certificate authority. `OMNIBOOK_ALLOW_LOCAL_INSECURE=1` permits unencrypted loopback connections for development only.

```sh
uv run omnibook migrate
uv run omnibook create-tenant --name "Example Business" --timezone UTC --industry general --admin first_admin
uv run omnibook create-admin --tenant-id 1 --username additional_admin
```

Provisioning commands prompt for application passwords. Database credentials come from the environment rather than command arguments. New tenants start with optional modules disabled; configure modules, resources, services and schedules through the domain API before booking.

## Python integration

```python
import os
from datetime import datetime, timezone

from omnibook.auth import authenticate
from omnibook.db.session import make_engine, transaction
from omnibook.services import book

engine = make_engine(os.environ["OMNIBOOK_DATABASE_URL"])
try:
    principal = authenticate(engine, tenant_id=1, login="first_admin", password=password)
    with transaction(engine, principal) as session:
        appointment = book(
            session,
            customer_id=customer_id,
            resource_service_id=resource_service_id,
            start_at=datetime(2035, 1, 8, 10, tzinfo=timezone.utc),
        )
        booking_id = appointment.id
finally:
    engine.dispose()
```

Here `password`, `customer_id` and `resource_service_id` are values supplied by the integrating backend. The resource/service pair must be active and the requested time must fall within configured availability. Authenticate on the backend and keep database credentials there. Do not construct a `Principal` from client-supplied user or tenant identifiers.

## Development and builds

```sh
uv run ruff check src tests
uv run ruff format --check src tests
uv run mypy src
uv run pytest
uv build
```

Hatchling produces the wheel and source distribution. The wheel includes the domain contract and versioned Alembic migration assets. Integration tests require a dedicated PostgreSQL database; see [development instructions](docs/development.md).

See [architecture](docs/architecture.md), [security](SECURITY.md), and [contributing](CONTRIBUTING.md) for the data model, trust boundary and change workflow.
