# Container deployment

The repository provides a pinned Python runtime image, PostgreSQL 17, a one-shot migration service, the API and an unprivileged Nginx TLS proxy. `uv.lock` controls Python dependencies; container base images are pinned by digest. Review and update those pins as patches are released.

## External configuration

Supply a private directory through `OMNIBOOK_SECRET_FILES`. It must contain:

- `db_password`, `runtime_password`, `migration_password`: separate database login secrets.
- `runtime_url`, `migration_url`: SQLAlchemy URLs targeting `db/omnibook`, with `sslmode=verify-full&sslrootcert=/run/secrets/ca_cert`.
- `ca_cert`, `db_cert`, `db_key`: a trusted CA and PostgreSQL certificate/key; the certificate must include DNS SAN `db`.
- `jwt_private`, `jwt_public`: matching RSA signing and verification keys.
- `proxy_cert`, `proxy_key`: certificate/key for the actual HTTPS domain.

The runtime login is `omnibook_runtime_login` and receives only `omnibook_app`. The migration login is `omnibook_migration_login` and receives only `omnibook_owner`. The API never mounts migration or database-administrator credentials. The database port is not published, and its network is internal. The proxy can reach the API through a separate gateway network.

Compose file-backed secrets are individual read-only mounts. Ensure the files are readable by their designated container accounts while restricting host directory access. File-backed Compose secrets do not provide an encrypted secret manager. Use your deployment platform's secret storage for production and keep all real credentials outside the repository.

Set the nonsecret values `OMNIBOOK_JWT_ISSUER`, `OMNIBOOK_JWT_AUDIENCE` and `OMNIBOOK_ALLOWED_HOSTS` (JSON list). Set `OMNIBOOK_CORS_ORIGINS` only for known UI origins. Compose also passes `OMNIBOOK_ACCESS_TOKEN_SECONDS`, `OMNIBOOK_SESSION_SECONDS` and `OMNIBOOK_INVITATION_SECONDS`, with the defaults documented in the API settings. The default bind is loopback port 8443; explicitly set `OMNIBOOK_BIND_ADDRESS` and `OMNIBOOK_HTTPS_PORT` when planning external ingress.

```sh
docker compose config --quiet
docker compose build
docker compose up -d --wait
```

The database initializes restricted group and login roles only on a new volume. The migration service must exit successfully before the API starts. API readiness verifies access to the deployed schema and rejects privileged runtime credentials. The proxy waits for API readiness. Changing initial password files does not rotate database passwords in an existing volume; rotate them through controlled database administration and update the connection secrets together.

## Disposable local development

Choose a new directory under an existing private parent, outside version control:

```sh
uv run --frozen python scripts/create_development_secrets.py "$PRIVATE_DIRECTORY"
```

This creates separate random credentials and 14-day certificates for `db` and loopback HTTPS, with a disposable CA. The script never overwrites a directory and does not print secrets. The private directory protects host access; files are readable for individual unprivileged container secret mounts. On Windows, restrict the directory ACL. These certificates and credentials are for disposable development only.

Use `localhost` in the allowed-host list and connect to `https://localhost:8443`, trusting the generated `ca_cert`. Do not disable certificate verification. Provision the first tenant using the migration service's CLI, which prompts for application passwords:

```sh
docker compose run --rm migrate omnibook create-tenant --name "Example Business" --timezone UTC --industry general --admin first_admin
```

Stop local services with `docker compose stop`. Preserve the database volume when it contains useful data. Maintain verified PostgreSQL backups and test restoration before production deployment.

## Repeatable deployment verification

Use a local Docker engine and Docker Compose 2.24.4 or later. Supply a new output directory under an existing private parent:

```sh
uv run --frozen python scripts/check_deployment.py "$PRIVATE_PARENT/deployment-check"
```

The checker generates disposable credentials and certificates, builds the current Dockerfile, and starts a unique Compose project with a new database volume. It first applies revision `0001`, provisions a business and a catalog record, then upgrades to the current schema and verifies those credentials, settings and catalog data through the runtime login. It publishes no ports by default. A client in the proxy's network namespace validates the HTTPS certificate and exercises login, resource/service setup, availability, booking, overlap rejection, confirmation, cancellation and audit history. It also exercises administrator invitations, acceptance, role denial, single use, logout, refresh rotation/replay and password changes. Additional checks cover the nonroot runtime account, database TLS, restricted database permissions and absence of migration credentials in the API container.

The same isolated PostgreSQL instance produces a custom-format `pg_dump` backup and restores it into a new database. Authentication and tenant-scoped queries run through the runtime login in the restored database; booking snapshots, audit events, the administrator's session state and invitation state must match the original. This checks the application's schema and data restoration, including database functions, policies and grants. Production restoration to a new PostgreSQL instance also requires separately managed login/group roles, credentials, certificates and server configuration; database dumps do not include those cluster-level settings.

The checker always attempts to stop its services and verifies that no project containers remain running. It preserves logs, the backup and stopped volumes for inspection. The output directory contains disposable secrets and must remain private. It refuses to reuse an existing output directory. These checks create synthetic data and do not use an existing application's database.

To verify a published loopback HTTPS endpoint as well, choose a free port:

```sh
uv run --frozen python scripts/check_deployment.py "$PRIVATE_PARENT/host-check" --https-port 18443
```

`--context` selects an explicit local Docker context when needed. The host check trusts the generated CA and retains certificate verification. A host connection failure is reported separately from successful checks inside the container network.

## Runtime and perimeter

The API uses a nonroot user, a read-only root filesystem, dropped capabilities, a bounded connection pool, concurrency and process limits, and graceful shutdown. It uses one worker by default. Nginx runs without root, applies TLS, body/header/time limits, IP request/connection limits, and HSTS. Login uses a 5-request/minute IP budget with a burst of 5; refresh, invitation acceptance and password changes share a 10-request/minute IP budget with a burst of 10. Application authentication limits also apply. Access logs are disabled to avoid storing tokens and query data. Nginx does not retry state-changing requests upstream. Forwarded headers are cleared and ignored by the API.

Before upgrading an existing deployment, preserve and verify a backup, run the migration service and restart API workers together. Revision `0003` preserves domain data and active sessions, revokes existing sessions tied to inactive identities or businesses, and prevents generic membership creation or account reassignment. Revision `0004` makes an active business part of the runtime tenant check, so an inactive business cannot continue through a service transaction even if a worker still holds an older principal. Review clients that use the deprecated membership POST and migrate them to invitation acceptance. Reactivating an identity requires a fresh login. Revision `0002` preserves domain data but requires clients to log in again because earlier access tokens lack persistent session records. Set `OMNIBOOK_SESSION_SECONDS` and `OMNIBOOK_INVITATION_SECONDS` through API configuration if the defaults do not fit the deployment; see the bounds in [API settings](api.md#running-the-server).

Review worker capacity, aggregate login budgets, distributed throttling, key rotation, monitoring, backup storage, production certificate renewal, UI origins and the deployment domain before exposing the service. The repository does not select those organization-specific policies automatically. See the [release and upgrade guide](release.md) for backup, recovery and publication conditions.

## Continuous verification

`.github/workflows/checks.yml` defines locked installation, Ruff, mypy, complete PostgreSQL/HTTPX tests with coverage, package builds and OpenAPI parity on Python 3.12 and 3.13. Its PostgreSQL trust authentication is confined to the disposable loopback CI service. `scripts/run_ci_tests.py` checks the CI environment and dedicated database name and fails if any test is skipped. A separate deployment job builds and exercises Compose, HTTPS and backup restoration with disposable TLS credentials. Only selected diagnostic logs are uploaded; credentials, certificates and database dumps are excluded from artifacts. The workflow does not publish packages or deploy services to an external environment.
