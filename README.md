# OmniBook Engine

A configurable booking engine for PostgreSQL, implemented with SQLAlchemy 2.0. It supports isolated business tenants, staff or shared calendars, optional customer fields, versioned forms, and atomic booking history.

This repository develops **OmniBook Engine**, the backend. **OmniBook** is the separate UI project and communicates with Engine through its HTTP API. See [project boundaries](docs/architecture.md#project-boundaries) for ownership and API compatibility.

The package includes persistence and domain services, a FastAPI/Pydantic HTTP API, short-lived RS256 JWT authentication and database-backed RBAC. Administrator-issued invitations, rotating refresh credentials and revocable sessions manage account access. Docker Compose, Nginx TLS configuration and GitHub Actions checks are supplied. See the authoritative [technology stack](docs/technology-stack.md) for responsibilities and implementation status.

## Requirements and installation

Use Python 3.12 or later, PostgreSQL 17, and uv 0.13.4 or later.

Repository development pins Python 3.12.16 and uv 0.13.4 with `mise.toml`. With mise installed, prepare the environment from the repository root:

```sh
mise trust mise.toml
mise install python uv
mise exec -- uv sync --frozen --extra dev
```

The project activates its `.venv` through mise once the environment exists. `.python-version` also selects the pinned interpreter for direct uv commands. Python libraries stay in the project environment; mise manages Python and uv. See [development setup](docs/development.md#mise-toolchain) for shell and IDE configuration.

For an independently configured Python and uv installation:

```sh
uv sync --frozen --extra dev
```

Install uv before running the development commands. The build backend is **Hatchling**. SQLAlchemy manages Python database access; psycopg 3 is its PostgreSQL driver. Application code does not open driver connections directly.

## Database setup

Create a database, then have a database administrator run `scripts/bootstrap_roles.sql` against it. The script creates two restricted group roles:

- `omnibook_owner`: owns the schema and is granted only to a dedicated migration login.
- `omnibook_app`: receives runtime permissions and is granted only to a dedicated runtime login.

Create separate login roles with SCRAM passwords through your database administration tooling. Do not grant the runtime login ownership, superuser privileges, database or role creation, replication, `BYPASSRLS`, or membership in `omnibook_owner`. The migration login must be able to `SET ROLE omnibook_owner`.

Set `OMNIBOOK_MIGRATION_URL` and `OMNIBOOK_DATABASE_URL` in the process environment. `.env.example` illustrates the URL format; the package does not automatically load `.env` files. Remote connections require `sslmode=verify-full` and a trusted certificate authority. `OMNIBOOK_ALLOW_LOCAL_INSECURE=1` permits unencrypted loopback connections for development only.

```sh
uv run omnibook migrate
uv run omnibook create-tenant --name "Example Business" --timezone UTC --industry general --admin first_admin
uv run omnibook create-admin --tenant-id 1 --username additional_admin
```

Provisioning commands prompt for application passwords. Database credentials come from the environment rather than command arguments. New tenants start with optional modules disabled; configure modules, resources, services and schedules through the domain API before booking.

Business administrators invite accounts through the HTTP API. Existing global accounts must prove their current password to accept an invitation. Operator recovery uses `uv run omnibook reset-password --username <username>` and revokes the account's sessions across businesses. See [account lifecycle](docs/api.md#invitations-and-account-ownership) for the complete policy.

## HTTP API and containers

See [HTTP API](docs/api.md) for routes, request contracts, signing keys and runtime settings, and [deployment](docs/deployment.md) for isolated containers and external secrets. The [OpenAPI contract](docs/openapi.json) describes the UI integration boundary.

`scripts/check_deployment.py` builds a disposable Compose project and verifies HTTPS, the booking lifecycle, restricted database access and backup restoration. See [deployment verification](docs/deployment.md#repeatable-deployment-verification) for prerequisites and private output handling.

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

## License

OmniBook Engine is licensed under the [MIT License](LICENSE).
