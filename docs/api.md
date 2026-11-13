# HTTP API

OmniBook Engine provides a versioned JSON API under `/v1`. The contract in [openapi.json](openapi.json) is generated from the application routes and explicit Pydantic DTOs. The separate OmniBook UI integrates through this contract.

## Running the server

Install the locked development environment with `uv sync --frozen --extra dev`. Configure the settings described below, then run:

```sh
uv run --frozen uvicorn omnibook.api:create_app --factory --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

`create_app(settings, engine=engine)` supports trusted programmatic configuration and test injection. Importing the package does not create a database connection. Settings are read at factory invocation. Environment `.env` files are not loaded automatically.

| Setting | Meaning |
| --- | --- |
| `OMNIBOOK_DATABASE_URL` | Restricted runtime SQLAlchemy connection URL |
| `OMNIBOOK_SECRETS_DIR` | Optional directory containing `omnibook_database_url` instead of the URL environment variable |
| `OMNIBOOK_JWT_PRIVATE_KEY_FILE` | PEM RSA signing key, at least 2048 bits |
| `OMNIBOOK_JWT_PUBLIC_KEY_FILES` | JSON object mapping key IDs to PEM public-key files, at most eight keys |
| `OMNIBOOK_JWT_ACTIVE_KID` | Signing key ID; its public key must match the private key |
| `OMNIBOOK_JWT_ISSUER`, `OMNIBOOK_JWT_AUDIENCE` | Required issuer and audience identifiers |
| `OMNIBOOK_ALLOWED_HOSTS` | Required JSON list of explicit accepted hostnames |
| `OMNIBOOK_CORS_ORIGINS` | Optional JSON list of HTTPS UI origins; loopback HTTP is allowed for development |
| `OMNIBOOK_ACCESS_TOKEN_SECONDS` | Access lifetime, 60–900 seconds; default 600 |
| `OMNIBOOK_ENABLE_DOCS` | Enables `/docs` and `/openapi.json`; default false |
| `OMNIBOOK_MAX_BODY_BYTES` | JSON body limit; default 300000 bytes |
| `OMNIBOOK_ALLOW_LOCAL_INSECURE` | Development exception for loopback PostgreSQL only |

Database TLS uses `sslmode=verify-full` and a trusted CA. Connection establishment is limited to ten seconds per PostgreSQL host. Do not place database URLs, private keys or passwords in source control. When both an environment URL and a runtime secret file are supplied, the explicit environment setting takes precedence.

## Authentication and authorization

`POST /v1/auth/token` accepts a JSON object containing `tenant_id`, `username` and `password`, then returns `access_token`, `token_type: bearer` and `expires_in`. Send the token only as `Authorization: Bearer <access_token>`. Passwords and tokens must be omitted from application, proxy and client logs.

The API verifies an explicit RS256 algorithm, known local `kid`, `typ: at+jwt`, signature, issuer, audience, expiration, issuance time, not-before time, subject, tenant ID, token use and unique token ID. Tokens carry identity rather than authorization decisions. Every protected operation starts a tenant transaction and rechecks active database membership, user and tenant status. `/v1/auth/me` returns the current identity and roles from the database.

Keep old public keys during rotation until their issued access tokens expire. Reload or restart workers after changing the keyring. Removing a key invalidates its tokens. Deactivating a membership or account prevents subsequent protected operations; removing a role changes authorization immediately. There is no refresh-token, public-registration, password-recovery or logout-revocation endpoint. Account creation remains an operational provisioning command.

Database row policies enforce object and tenant access. The API selects resource classes on the server and accepts only explicit editable fields. Clients cannot submit tenant context, database credentials, password hashes, booking snapshots, log actors or generated record IDs.

## Routes

| Paths | Operations |
| --- | --- |
| `/health/live`, `/health/ready` | Process liveness; schema access and restricted database-role readiness |
| `/v1/auth/token`, `/v1/auth/me` | Login; current authenticated identity |
| `/v1/appointments` | List, get and create bookings |
| `/v1/appointments/{id}/status` | Validated status transition |
| `/v1/appointments/{id}/reschedule` | Atomic cancellation and replacement booking |
| `/v1/appointments/{id}/events` | Read ordered booking history, bounded by `after` sequence and `limit` |
| `/v1/availability` | Available ISO instants for a resource/service pair and tenant civil date |
| `/v1/categories`, `/v1/services`, `/v1/resource-services` | Tenant catalog CRUD |
| `/v1/resources` | Atomic resource creation, read, update and deletion when unused |
| `/v1/providers` | Read and update authorized provider profiles; create staff profiles with their resources |
| `/v1/customers`, `/v1/customer-phones`, `/v1/customer-addresses`, `/v1/provider-phones` | Authorized profile and contact CRUD |
| `/v1/weekly-schedules`, `/v1/schedule-breaks`, `/v1/schedule-exceptions` | Calendar CRUD, subject to protected-booking constraints |
| `/v1/form-definitions`, `/v1/form-schemas`, `/v1/field-policies` | Form families, versioned definitions and field policy CRUD |
| `/v1/memberships` | Administrator-only membership read, create and update for existing accounts |
| `/v1/memberships/{id}/roles` | Administrator-only role assignment; DELETE includes the role code in the path |
| `/v1/tenant`, `/v1/config` | Read current tenant settings; administrator-only patches |

Record collections return `{items, next_cursor}`. Use `limit` (1–100, default 50) and `after` for numeric keyset pagination. Form families use `after_key` and their textual `schema_key`. New family keys use letters, digits, underscores, dots or hyphens, starting with a letter. A null cursor marks the end. Concurrent changes can affect later pages; pagination is not a database snapshot.

JSON IDs must be positive bigint integers; boolean, floating and string IDs are rejected. Numeric path IDs require canonical positive decimal text. Monetary inputs are exact decimal strings with at most two fractional digits; monetary outputs are strings. Booking instants require offsets. Schedule weekday numbers follow the domain calendar: Saturday=0, Sunday=1, Monday=2, Tuesday=3, Wednesday=4, Thursday=5, Friday=6. Schedule times are civil clock values without offsets; dates and calendar interpretation use the tenant's IANA zone. JSON must have unique object keys, finite numbers, bounded bodies and bounded nesting. Form and custom-data validation also applies the domain limits.

PATCH requests reject protected and unknown fields, empty changes and null values for required fields. Nullable fields can be cleared explicitly. Referenced records and history cannot be deleted in ways that violate native constraints. Appointment history is append-only; use dedicated booking commands.

## Transactions and errors

Handlers own their transaction contexts, validate response DTOs while the session is open and finish the commit before returning success. A deferred constraint failure therefore returns an error and rolls back the command. Rescheduling and staff-resource/profile creation remain atomic.

| HTTP status | Meaning |
| --- | --- |
| 400 / 413 / 415 | Invalid JSON or host; oversized body; unsupported body format |
| 401 / 403 | Invalid or missing authentication; denied operation or inactive membership |
| 404 | Missing or RLS-hidden record |
| 409 | Database constraint rejected the change, including deferred constraints |
| 422 | Request or domain validation failed |
| 429 | Authentication or perimeter capacity/rate limit reached |
| 503 | Database unavailable, lock/statement timeout or retryable transaction failure |
| 500 | Unexpected server failure |

Domain, authentication and request-validation errors use `{error: {code, message}}`; request validation may include field paths and error types. Error responses exclude raw request values, secrets, SQL and internal exception details. Host/protocol and proxy-generated rejections may use the middleware or Nginx response format. Errors and API responses carry `Cache-Control: no-store`.

The per-process login limiter bounds account attempts, peer attempts, memory and Argon2 verification concurrency. Behind the supplied proxy, the application sees the proxy as its peer, so its peer budget is an aggregate login budget; Nginx independently limits real client IPs. Multiple workers or replicas require a shared production limiter and capacity planning. Uvicorn ignores forwarded headers in the supplied configuration.

Regenerate the contract after route or DTO changes:

```sh
uv run --frozen python scripts/export_openapi.py --output docs/openapi.json
```
