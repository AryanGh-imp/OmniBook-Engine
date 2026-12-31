# Changelog

## 0.2.0 — 2026-12-31

### Added

- Add optional filters to `GET /v1/appointments`: `start_from` and `start_to` (offset-aware ISO 8601 instants over `start_at`, inclusive), `status`, `resource_service_id` and `customer_id`. Filters compose with the existing `limit`/`after` id-ordered cursor pagination under RLS; reversed time bounds return a controlled `422`.
- Include `username` and alphabetically sorted `roles` in administrator-only `MembershipView` responses for `GET /v1/memberships` and `GET /v1/memberships/{id}`.
- Add optional `q` search to `GET /v1/customers` for case-insensitive matching against `membership_code`, `first_name` and `last_name`; input is trimmed, limited to 100 characters, and SQL wildcard characters are escaped literally.
- Add migration `0006` enabling row-level security on global `Users` for the runtime role: administrators can read only `id` and `username` of users belonging to the active tenant; `password_hash` and foreign users remain inaccessible.

### Changed

- Bump package, API, quickstart default image, documentation and OpenAPI contract to `0.2.0` (migration head `0006`).
- Add PostgreSQL/HTTPX regressions for filtered pagination, tenant isolation of the membership directory, customer search escaping/RLS and a real upgrade from `0001` to head.

### Security

- Membership directory reads remain administrator-only at the HTTP layer and are additionally constrained by tenant-membership RLS at the database boundary; no user password or status columns are exposed.

## 0.1.0 — 2026-12-22

### Added

- Add the `omnibook create-dev-secrets` CLI command for Docker-only local trial setup, with atomic non-overwriting file creation, empty bind-mount directory support, `--env-secret-dir` and a compatibility wrapper in `scripts/create_development_secrets.py`.
- Add the `omnibook init-quickstart` CLI command for a zero-clone Docker-only local trial: it copies packaged deployment templates, renders `compose.yaml` without source builds from a published image, writes disposable secrets and 14-day self-signed certificates in `./secrets`, and writes `.env` beside `compose.yaml` with `OMNIBOOK_SECRET_FILES=./secrets`; it rejects non-empty directories and symlinks atomically. The container image now includes the quickstart templates read-only for its nonroot user.
- Document a four-command Docker-only Docker Hub quick start with no `git clone`, Python or uv, keep the source build path for contributors and extend the deployment checker with a real zero-clone quickstart run.

### Changed

- Scope deferred invariant checks to changed rows and indexed lookups (migration `0005`), preserving overlap, history, calendar, policy and membership constraints without full-tenant scans on writes.
- Refresh the container base image digest and apply available OS package fixes during the image build, without changing the runtime user or container settings.
- Add scoped-invariant regression tests and a 10,000-appointment booking/reschedule latency check.

### Fixed

- Keep OpenAPI error descriptions explicit so generated contracts are identical on Python 3.12 and 3.13; Python 3.13 changed the default phrases for HTTP 413 and 422.
- Parse the provisioning JSON from the final log line during deployment verification so Docker Compose lifecycle output cannot break the check.
- Forward the real client address from Nginx and restrict Uvicorn proxy-header trust to the fixed internal proxy address, giving each client an independent authentication rate budget and ignoring forged headers from untrusted senders.
- Reject customer/provider contact ownership reassignment in PATCH and service updates, and validate both previous and new owners in the deferred SQL invariant.
- Re-enable test triggers in `finally` during large-tenant seeding so failed tests cannot leave the schema without triggers.
- Create local JWT key directories with private permissions and write key files atomically with explicit private/public modes.
- Require invitation acceptance for membership creation, preserve account ownership, and enforce administrator permission for profile account-link changes.
- Revoke sessions permanently on business, membership or account deactivation, including inactive records during migration `0003`.
- Apply bounded standard-field validation before profile changes and provider bookings; roll back rejected contact and address commands locally.
- Reject invalid JSON Unicode, malformed CORS ports and datetime inputs for calendar dates; align reason limits and OpenAPI error envelopes with runtime behavior.
- Require an active business for every runtime transaction and reject datetime query values for availability dates.

### Packaging

- Include the MIT license, authors, keywords and classifiers in package metadata and distribution artifacts.
- Document the local JWT key generator and verify a clean wheel installation.

### Documentation

- Rewrite the README around local setup, configuration, API examples, Docker deployment, testing and troubleshooting.
- Display the README logo at its natural size so the project artwork is clearly visible.
- Add the security policy, Contributor Covenant code of conduct, release and upgrade guide, issue templates and pull-request checklist.
- Document migration `0004` and the active-business runtime boundary.

### Development

- Pin the local mise Python and uv toolchain and preserve the selected Python version in the CI matrix.
- Add `.editorconfig`, Dependabot configuration and a non-overwriting local JWT key generator.
- Update the GitHub Actions pins to Node.js 24 releases and ignore SQLAlchemy 2.1 updates outside the pinned `2.0` compatibility range.

Migration `0003`, `0004`, `0005` and `0006` are forward-only. The legacy membership POST remains available as a deprecated operation returning 422 with an invitation requirement.

## 0.3.0 (planned)

### Medium

- Bound PostgreSQL regular-expression and JSON evaluation work for configurable fields and form validation so complex patterns or documents cannot consume unbounded database CPU.
- Use `CREATE INDEX CONCURRENTLY` in future migrations that add indexes to large tables, so upgrades avoid holding long write-blocking locks.
