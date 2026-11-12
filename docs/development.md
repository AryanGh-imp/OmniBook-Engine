# Development

## Environment

Use Python 3.12 or later and uv 0.13.4 or later, then install the environment with `uv sync --extra dev`. uv manages dependencies and the project environment; Hatchling builds the package. PostgreSQL tests use an isolated database with restricted runtime credentials and an owner-capable migration login. Run `scripts/bootstrap_roles.sql` as an administrator and configure those logins as described in the README.

Set these environment variables before running tests:

- `OMNIBOOK_TEST_MIGRATION_URL`: SQLAlchemy PostgreSQL URL for the migration login.
- `OMNIBOOK_TEST_DATABASE_URL`: URL for the restricted runtime login.

Both URLs must address the same dedicated database whose name starts with `omnibook_test`. Tests migrate that database and truncate application tables between cases. Never point them at a production, staging or shared development database. Test fixtures use synthetic records and fresh application passwords.

```sh
uv run pytest -q
uv run ruff check src tests
uv run ruff format --check src tests
uv run mypy src
```

Without connection URLs, PostgreSQL tests are skipped; a skipped run does not validate database behavior. Unit and packaging tests still run. Do not commit execution reports or connection configuration.

## Migrations

Use `omnibook migrate` for deployment, or `omnibook.migration.upgrade(engine)` from trusted administration code. Revision state resides in the restricted `omnibook_migrations` schema. Upgrades run inside a SQLAlchemy transaction and take a migration advisory lock.

`alembic.ini` points to the migration environment shipped inside the package. From a source checkout, use Alembic to create a new revision after changing models. Review generated changes and add explicit operations for functions, triggers, row policies and grants. Keep applied revisions immutable.

## Packaging

```sh
uv build
```

Hatchling writes a wheel and source distribution to `dist/`. The wheel contains the runtime package, domain contract and migration resources. The source distribution also includes tests, development documentation and the role bootstrap script. Install the wheel into a clean environment and verify its CLI and packaged migrations before release.

HTTPX is the selected client for API integration tests when FastAPI endpoints are implemented. It is available in the development extra. Follow [the technology stack](technology-stack.md) for API, authentication and deployment decisions.

Security-related dependency minimums apply to the test runner, HTTP client dependencies and migration templating. Mako is used by Alembic to generate revisions; it does not provide a UI for Engine. Keep these constraints when updating dependencies.
