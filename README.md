<!-- Project logo placeholder: add the real image at docs/assets/logo.png. -->
<p align="center"><sub>Logo placeholder: <code>docs/assets/logo.png</code></sub></p>

# OmniBook Engine

A configurable, tenant-aware booking backend for PostgreSQL. OmniBook Engine owns booking
rules, persistence, authentication, authorization, migrations and the HTTP contract. The
OmniBook UI is a separate project that talks to this backend only through its API.

![Python](https://img.shields.io/badge/python-3.12%2B-blue)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## What it is

OmniBook Engine is designed for appointment-based businesses such as clinics, salons and
service offices. Each business is an isolated **tenant** with its own time zone, terminology,
enabled modules, field policies, forms and booking policy.

The engine provides:

- Multi-tenant data isolation with composite tenant keys and PostgreSQL row-level security.
- Staff or shared-business calendars, services, resources and service/resource pairs.
- Weekly schedules, breaks, date exceptions, time-zone-aware availability and overlap checks.
- Atomic booking creation, cancellation, status history and replacement bookings.
- Configurable customer/provider/service fields and versioned JSON Schema forms.
- Argon2id passwords, short-lived RS256 access tokens, rotating refresh credentials and
  revocable sessions.
- Administrator-issued invitations; there is no public registration endpoint.
- FastAPI/Pydantic HTTP API, Docker Compose deployment, Nginx TLS configuration and GitHub
  Actions checks.

OmniBook Engine does **not** provide the UI, invitation delivery, automated recovery email,
payment processing or an organization-specific production secret manager. Those belong to the
UI project or the deployment environment.

## Architecture overview

```text
OmniBook UI (separate repository)
        │  HTTPS + JSON + Bearer JWT
        ▼
Nginx (TLS, request limits, no access log)
        ▼
FastAPI application
  ├─ request/body/JSON boundaries
  ├─ explicit Pydantic DTOs
  ├─ RS256 access tokens + persistent sessions
  └─ tenant transactions
        ▼
services: bookings, records, availability, roles
        ▼
SQLAlchemy 2.0 + psycopg 3
        ▼
PostgreSQL 17
  ├─ schema, indexes, composite keys, deferred constraints
  ├─ row-level security and restricted group roles
  ├─ append-only history and immutability triggers
  └─ SECURITY DEFINER functions for tenant checks and booking rules
```

<!-- Overview image placeholder: docs/assets/overview.png -->
<p align="center"><sub>Overview image placeholder: <code>docs/assets/overview.png</code></sub></p>

## Requirements

- Python 3.12 or later (the repository pins 3.12.16 with mise).
- PostgreSQL 17.
- uv 0.13.4 or later.
- mise is recommended for the pinned local toolchain.
- Docker and Docker Compose 2.24.4 or later for the container path.
- Git.

Local installation and Docker are separate paths. The local path uses your own PostgreSQL and
API process; the Docker path builds the pinned image and starts PostgreSQL, migrations, the API
and Nginx together.

## Quick start: local installation

Run the remaining commands from the repository root.

### 1. Clone and enter the repository

```sh
git clone <repository-url> "OmniBook Engine"
cd "OmniBook Engine"
```

### 2. Install the toolchain

With mise:

```sh
mise trust mise.toml
mise install python uv
mise exec -- uv sync --frozen --extra dev
```

If Python and uv are already installed, `uv sync --frozen --extra dev` is enough. The project
environment is `.venv`; do not commit it.

On Windows PowerShell, if a shell function consumes the bare `--` separator, use
`mise.exe exec -- uv ...` or `mise exec "--" uv ...`.

### 3. Prepare PostgreSQL

Create a database as a PostgreSQL administrator:

```sh
createdb -U postgres omnibook
psql -U postgres -d omnibook -f scripts/bootstrap_roles.sql
```

`bootstrap_roles.sql` creates two `NOLOGIN` group roles:

- `omnibook_owner` owns the schema and is used only by the migration login.
- `omnibook_app` receives runtime permissions and is used only by the runtime login.

Create two separate login roles and grant the matching groups. Replace the placeholder
passwords with generated values and keep them outside source control:

```sh
psql -U postgres -d omnibook -c "CREATE ROLE omnibook_migration_login LOGIN PASSWORD '<generated-password>';"
psql -U postgres -d omnibook -c "CREATE ROLE omnibook_runtime_login LOGIN PASSWORD '<generated-password>';"
psql -U postgres -d omnibook -c "GRANT omnibook_owner TO omnibook_migration_login;"
psql -U postgres -d omnibook -c "GRANT omnibook_app TO omnibook_runtime_login;"
psql -U postgres -d omnibook -c "GRANT CONNECT ON DATABASE omnibook TO omnibook_owner, omnibook_app;"
```

The migration login must be able to `SET ROLE omnibook_owner`. The runtime login must not own
the schema, be a superuser, create roles/databases, bypass RLS or join `omnibook_owner`.

Remote connections require `sslmode=verify-full` and a trusted CA. Loopback connections can use
`OMNIBOOK_ALLOW_LOCAL_INSECURE=1` for disposable development only.

### 4. Generate local JWT keys

Choose a private directory outside version control and generate a matching RSA key pair:

```sh
uv run --frozen python scripts/create_jwt_keys.py ../omnibook-secrets
```

The script refuses to overwrite existing files and prints only the created paths. Keep the
private key private. For production, use your secret manager and key-rotation procedure.

### 5. Configure the environment

The program does **not** load `.env` files automatically. Export the variables in the process
that runs the CLI or API. `.env.example` lists the complete set with safe placeholders.

```sh
export OMNIBOOK_DATABASE_URL='postgresql+psycopg://omnibook_runtime_login:<password>@127.0.0.1:5432/omnibook'
export OMNIBOOK_MIGRATION_URL='postgresql+psycopg://omnibook_migration_login:<password>@127.0.0.1:5432/omnibook'
export OMNIBOOK_ALLOW_LOCAL_INSECURE=1

export OMNIBOOK_JWT_PRIVATE_KEY_FILE='/absolute/path/omnibook-secrets/private.pem'
export OMNIBOOK_JWT_PUBLIC_KEY_FILES='{"local":"/absolute/path/omnibook-secrets/public.pem"}'
export OMNIBOOK_JWT_ACTIVE_KID='local'
export OMNIBOOK_JWT_ISSUER='http://127.0.0.1:8000'
export OMNIBOOK_JWT_AUDIENCE='omnibook-engine'
export OMNIBOOK_ALLOWED_HOSTS='["127.0.0.1","localhost"]'
export OMNIBOOK_CORS_ORIGINS='[]'
export OMNIBOOK_ENABLE_DOCS=1
```

PowerShell equivalent:

```powershell
$env:OMNIBOOK_DATABASE_URL = 'postgresql+psycopg://omnibook_runtime_login:<password>@127.0.0.1:5432/omnibook'
$env:OMNIBOOK_MIGRATION_URL = 'postgresql+psycopg://omnibook_migration_login:<password>@127.0.0.1:5432/omnibook'
$env:OMNIBOOK_ALLOW_LOCAL_INSECURE = '1'
$env:OMNIBOOK_JWT_PRIVATE_KEY_FILE = 'C:\path\to\omnibook-secrets\private.pem'
$env:OMNIBOOK_JWT_PUBLIC_KEY_FILES = '{"local":"C:\\path\\to\\omnibook-secrets\\public.pem"}'
$env:OMNIBOOK_JWT_ACTIVE_KID = 'local'
$env:OMNIBOOK_JWT_ISSUER = 'http://127.0.0.1:8000'
$env:OMNIBOOK_JWT_AUDIENCE = 'omnibook-engine'
$env:OMNIBOOK_ALLOWED_HOSTS = '["127.0.0.1","localhost"]'
$env:OMNIBOOK_ENABLE_DOCS = '1'
```

### 6. Apply migrations

```sh
uv run --frozen omnibook migrate
```

Migrations are forward-only. A failed command rolls back its transaction; restoring a reviewed
backup or writing a new forward migration is the recovery path. Applied revisions are immutable.

### 7. Create the first business and administrator

```sh
uv run --frozen omnibook create-tenant \
  --name "Example Business" \
  --timezone UTC \
  --industry general \
  --admin first_admin
```

The command prompts for the application password and prints the tenant ID. New tenants start
with optional modules disabled. Additional administrators can be added with:

```sh
uv run --frozen omnibook create-admin --tenant-id <tenant-id> --username second_admin
```

Operator recovery of a global account is available through:

```sh
uv run --frozen omnibook reset-password --username <username>
```

Recovery revokes all of that account's sessions across businesses. Verify account ownership
through an appropriate process before running it.

### 8. Start the API

```sh
uv run --frozen uvicorn omnibook.api:create_app \
  --factory --host 127.0.0.1 --port 8000 \
  --no-proxy-headers --no-access-log
```

`create_app(settings, engine=...)` also supports trusted programmatic configuration and test
injection. Importing the package does not open a database connection.

### 9. Verify readiness

```sh
curl http://127.0.0.1:8000/health/live
curl http://127.0.0.1:8000/health/ready
```

`/health/live` checks the process. `/health/ready` checks core/session schema access and rejects
a privileged or schema-owner runtime role.

### 10. Explore the API

With `OMNIBOOK_ENABLE_DOCS=1`, open:

- `http://127.0.0.1:8000/docs`
- `http://127.0.0.1:8000/openapi.json`

The committed contract is [`docs/openapi.json`](docs/openapi.json). Docs are disabled by default
outside local development.

## Configuration

The full settings table is in [`docs/api.md`](docs/api.md#running-the-server). The most important
variables are:

| Variable | Required | Purpose |
| --- | --- | --- |
| `OMNIBOOK_DATABASE_URL` | yes | Restricted runtime SQLAlchemy URL |
| `OMNIBOOK_MIGRATION_URL` | CLI only | Owner-capable migration/provisioning URL |
| `OMNIBOOK_MIGRATION_URL_FILE` | container alternative | File containing the migration URL |
| `OMNIBOOK_JWT_PRIVATE_KEY_FILE` | yes | PEM RSA signing key, at least 2048 bits |
| `OMNIBOOK_JWT_PUBLIC_KEY_FILES` | yes | JSON object mapping key IDs to public-key files |
| `OMNIBOOK_JWT_ACTIVE_KID` | yes | Active signing key ID |
| `OMNIBOOK_JWT_ISSUER` / `OMNIBOOK_JWT_AUDIENCE` | yes | Required token issuer and audience |
| `OMNIBOOK_ALLOWED_HOSTS` | yes | JSON list of accepted hostnames |
| `OMNIBOOK_CORS_ORIGINS` | no | JSON list of HTTPS UI origins |
| `OMNIBOOK_ENABLE_DOCS` | no | Enable `/docs` and `/openapi.json`; default false |
| `OMNIBOOK_MAX_BODY_BYTES` | no | JSON body limit; default 300000 |
| `OMNIBOOK_ALLOW_LOCAL_INSECURE` | development only | Permit loopback PostgreSQL without TLS |
| `OMNIBOOK_SECRETS_DIR` | container | Directory containing `omnibook_database_url` |
| `OMNIBOOK_SECRET_FILES` | Compose | Host directory of file-backed Compose secrets |

Never commit database passwords, private keys, invitation tokens or environment files.

## API usage

All protected routes require `Authorization: Bearer <access_token>`. The examples below are
short and use placeholders; see [`docs/api.md`](docs/api.md) for the complete contract.

### Authenticate

```sh
curl -s http://127.0.0.1:8000/v1/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"tenant_id":1,"username":"first_admin","password":"<application-password>"}'
```

The response contains `access_token`, `token_type`, `expires_in` and `refresh_token`. Store the
refresh token only in a secure client store; never put credentials in URLs or logs.

### Provision a minimal catalog

Replace `<token>` with the access token. Capture the returned IDs:

```sh
curl -s http://127.0.0.1:8000/v1/services \
  -H "Authorization: Bearer <token>" -H 'Content-Type: application/json' \
  -d '{"title":"Consultation","duration_minutes":30,"buffer_time_minutes":10,"base_price":"50.00","currency":"USD"}'

curl -s http://127.0.0.1:8000/v1/resources \
  -H "Authorization: Bearer <token>" -H 'Content-Type: application/json' \
  -d '{"name":"Office Calendar","kind":"BUSINESS_CALENDAR"}'

curl -s http://127.0.0.1:8000/v1/resource-services \
  -H "Authorization: Bearer <token>" -H 'Content-Type: application/json' \
  -d '{"resource_id":<resource-id>,"service_id":<service-id>}'

curl -s http://127.0.0.1:8000/v1/customers \
  -H "Authorization: Bearer <token>" -H 'Content-Type: application/json' \
  -d '{"membership_code":"DEMO-001"}'

curl -s http://127.0.0.1:8000/v1/weekly-schedules \
  -H "Authorization: Bearer <token>" -H 'Content-Type: application/json' \
  -d '{"resource_id":<resource-id>,"weekday":2,"start_time":"09:00:00","end_time":"12:00:00","valid_from":"2035-01-01"}'
```

Weekday follows the domain calendar: Saturday=0, Sunday=1, Monday=2, Tuesday=3, Wednesday=4,
Thursday=5, Friday=6.

### Availability

```sh
curl -s 'http://127.0.0.1:8000/v1/availability?resource_service_id=<pair-id>&day=2035-01-08&step_minutes=30' \
  -H "Authorization: Bearer <token>"
```

Dates use exactly `YYYY-MM-DD`; booking instants use ISO 8601 with an offset.

### Create a booking

```sh
curl -s http://127.0.0.1:8000/v1/appointments \
  -H "Authorization: Bearer <token>" -H 'Content-Type: application/json' \
  -d '{"customer_id":<customer-id>,"resource_service_id":<pair-id>,"start_at":"2035-01-08T10:00:00+00:00"}'
```

The first status is `PENDING`. Status changes use `POST /v1/appointments/{id}/status`;
replacement bookings use `POST /v1/appointments/{id}/reschedule`.

## Docker deployment

The supplied Compose file is a production-oriented deployment example, not a substitute for
your organization's secret manager, DNS, certificate renewal, monitoring or backup policy.

### 1. Create disposable development secrets

Choose a new directory outside the repository:

```sh
uv run --frozen python scripts/create_development_secrets.py ../omnibook-secrets
```

This creates separate database passwords, a disposable CA, PostgreSQL and Nginx certificates
and matching JWT keys. It never overwrites a directory and does not print secret values. The
certificates are valid for 14 days and are for disposable development only.

### 2. Configure Compose

```sh
export OMNIBOOK_SECRET_FILES='../omnibook-secrets'
export OMNIBOOK_JWT_ISSUER='https://localhost'
export OMNIBOOK_JWT_AUDIENCE='omnibook-engine'
export OMNIBOOK_ALLOWED_HOSTS='["localhost"]'
```

### 3. Build and start

```sh
docker compose config --quiet
docker compose build
docker compose up -d --wait
```

The database initializes its restricted roles only on a new volume. The one-shot migration
service must finish successfully before the API starts. Nginx waits for API readiness.

### 4. Verify HTTPS

```sh
curl --cacert ../omnibook-secrets/ca_cert https://localhost:8443/health/ready
```

Do not disable certificate verification. The default bind is loopback port 8443; set
`OMNIBOOK_BIND_ADDRESS` and `OMNIBOOK_HTTPS_PORT` deliberately for external ingress.

### 5. Create the first business

```sh
docker compose run --rm migrate omnibook create-tenant \
  --name "Example Business" --timezone UTC --industry general --admin first_admin
```

### 6. Logs and shutdown

```sh
docker compose logs -f api
docker compose stop
```

The database volume persists. Changing initial password files does not rotate passwords in an
existing volume; rotate them through controlled database administration and update the
connection secrets together. Maintain verified backups and test restoration before production.

For the full deployment and verification procedure, see
[`docs/deployment.md`](docs/deployment.md).

## Testing

Integration tests require a dedicated PostgreSQL database whose name starts with
`omnibook_test`. Both URLs must address the same database and use separate migration/runtime
logins. Tests truncate application tables between cases; never point them at production,
staging or a shared development database.

```sh
export OMNIBOOK_TEST_MIGRATION_URL='postgresql+psycopg://omnibook_migration_login:<password>@127.0.0.1:5432/omnibook_test_local'
export OMNIBOOK_TEST_DATABASE_URL='postgresql+psycopg://omnibook_runtime_login:<password>@127.0.0.1:5432/omnibook_test_local'

uv run --frozen pytest -q
uv run --frozen ruff check src tests scripts
uv run --frozen ruff format --check src tests scripts
uv run --frozen mypy src
uv run --frozen python scripts/export_openapi.py --output /tmp/openapi.json
```

Without the two test URLs, PostgreSQL tests are skipped. A skipped run does not validate
database behavior. CI requires every PostgreSQL test to run without skips.

## Development

Select `.venv/Scripts/python.exe` on Windows or `.venv/bin/python` on Unix as the project
interpreter. Mark `src` as a source root and `tests` as a test source root. Exclude
`Project Reports`, `temp docs` and generated caches from indexing.

See [`docs/development.md`](docs/development.md) for the mise toolchain, migration workflow,
packaging and CI details. Schema changes require a new Alembic revision; do not edit applied
revisions. Add explicit SQL for functions, triggers, policies and grants, and test the upgrade
on a populated database.

## Project structure

```text
src/omnibook/
  auth.py                 password hashing and tenant-aware authentication
  domain.py               field, amount, JSON and form validation
  services/               bookings, records, availability and roles
  api/                    FastAPI factory, settings, tokens, sessions, DTOs and routes
  db/models/              26 SQLAlchemy mappings in topic modules
  db/migrations/          Alembic revisions and native PostgreSQL SQL
  migration.py            transactional migration runner
  provisioning.py         tenant and administrator provisioning
  cli.py                  operational commands
tests/                    PostgreSQL/HTTPX integration and unit tests
scripts/                  deployment checks, OpenAPI export, CI and key generation
docs/                     architecture, API, development, deployment and release notes
deploy/                   Nginx and PostgreSQL TLS configuration
```

`Project Reports/` and `temp docs/` are ignored local material and are not part of the package.

## Documentation

- [Architecture](docs/architecture.md)
- [HTTP API](docs/api.md)
- [Development](docs/development.md)
- [Container deployment](docs/deployment.md)
- [Technology stack](docs/technology-stack.md)
- [Release and upgrade guide](docs/release.md)
- [Security policy](SECURITY.md)
- [Changelog](CHANGELOG.md)

## Security

Report vulnerabilities privately; do not open a public issue with credentials, customer data or
an exploit. See [`SECURITY.md`](SECURITY.md) for the policy, scope, supported versions and
disclosure process.

## Contributing

Read [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md). Keep
public documentation and code comments in English, use synthetic test data, and exclude
generated reports, secrets and build output from commits.

## License

OmniBook Engine is licensed under the [MIT License](LICENSE).

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `Invalid PostgreSQL connection URL` | Use `postgresql+psycopg://...`; remote URLs need `sslmode=verify-full` and a trusted CA. |
| `Runtime must not use a privileged/schema-owner role` | Grant `omnibook_app`, not `omnibook_owner`, to the runtime login. |
| `Inactive or foreign membership` | Verify the tenant, user and membership are active. |
| Migration fails | Run it with the migration login; inspect the transaction error and restore a verified backup if a forward fix is required. |
| `JWT` key errors | Confirm private/public keys match, are RSA keys of at least 2048 bits, and the active key ID exists. |
| `Missing environment variable` | Export the required settings in the same process; the app does not load `.env`. |
| Port already in use | Change `--port` for local runs or `OMNIBOOK_HTTPS_PORT` for Compose. |
| PostgreSQL tests are skipped | Set both `OMNIBOOK_TEST_*` URLs to the same `omnibook_test*` database. |
