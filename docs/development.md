# Development

## Environment

Use Python 3.12 or later and uv 0.13.4 or later, then install the environment with `uv sync --frozen --extra dev`. uv manages dependencies and the project environment; Hatchling builds the package. PostgreSQL tests use an isolated database with restricted runtime credentials and an owner-capable migration login. Run `scripts/bootstrap_roles.sql` as an administrator and configure those logins as described in the README.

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

## IDE setup

Select the project environment interpreter (`.venv/Scripts/python.exe` on Windows or `.venv/bin/python` on Unix). Mark `src` as a source root and `tests` as a test source root. Exclude virtual environments, `Project Reports`, `temp docs` and generated caches or build outputs from indexing. Keep interpreter, package requirement and unresolved reference inspections enabled.

Service signatures expose SQLAlchemy engine and session types and preserve the mapped result type for generic record operations. Run the static checks above from the repository root before investigating IDE-specific diagnostics.

## Migrations

Use `omnibook migrate` for deployment, or `omnibook.migration.upgrade(engine)` from trusted administration code. Revision state resides in the restricted `omnibook_migrations` schema. Upgrades run inside a SQLAlchemy transaction and take a migration advisory lock.

`alembic.ini` points to the migration environment shipped inside the package. From a source checkout, use Alembic to create a new revision after changing models. Review generated changes and add explicit operations for functions, triggers, row policies and grants. Keep applied revisions immutable.

When adding a mapping, place it in the relevant `src/omnibook/db/models/` module and export it from the package's `__init__.py` so it joins the shared metadata. Moving a mapping between modules or reusing mapping helpers requires no migration when database metadata remains identical. Validate registration in a fresh process and run the PostgreSQL metadata comparison after such changes.

## Packaging

```sh
uv build
```

Hatchling writes a wheel and source distribution to `dist/`. The wheel contains the runtime package, domain contract and migration resources. The source distribution also includes tests, development documentation and the role bootstrap script. Install the wheel into a clean environment and verify its CLI and packaged migrations before release.

HTTPX directly exercises the ASGI application and real PostgreSQL transactions in API integration tests. It is available in the development extra. Follow [the technology stack](technology-stack.md) for API, authentication and deployment decisions.

Security-related dependency minimums apply to the test runner, HTTP client dependencies and migration templating. Mako is used by Alembic to generate revisions; it does not provide a UI for Engine. Keep these constraints when updating dependencies.


## API contracts and CI

Run Ruff on `src tests scripts`. HTTP tests check authentication, live RBAC, object isolation, transactional booking behavior, deferred commit failures, bounded inputs and safe error responses. Regenerate `docs/openapi.json` with `scripts/export_openapi.py` after HTTP contract changes. The export uses ephemeral keys and never connects to a database.

The committed `uv.lock` must match `pyproject.toml`; use `uv lock` after intentional dependency edits and verify a frozen install. Build and verify both distributions. CI requires every PostgreSQL test to run without skips and compares the generated OpenAPI document with the committed contract. See [deployment](deployment.md) for container and verification configuration.


Sequence-backed defaults use `compare_server_defaults` when configuring Alembic autogeneration. It compares sequence identities without calling `nextval`, detects changed allocators and prevents metadata inspection from advancing record IDs. Keep the callback enabled when configuring custom migration contexts.
