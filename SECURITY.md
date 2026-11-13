# Security

## Trust boundary

The runtime database credential belongs to the trusted backend. PostgreSQL row-level security uses transaction-local tenant and user settings installed by `transaction()` after authentication. Anyone who obtains that credential can set those settings, so do not expose it to browsers, customers or untrusted plugins. `Principal` is an internal authenticated identity, not a request payload.

Runtime transactions reject privileged or schema-owner connections and verify active tenant membership. Migration and provisioning commands require a separate owner login. Group roles are `NOLOGIN`; neither application group should have superuser, role-management or row-security bypass privileges. Database administrators remain privileged and must be governed operationally.

## Data protections

- Composite tenant keys and foreign keys prevent cross-tenant references. Row-level policies restrict reads and writes by membership and role.
- Booking operations coordinate tenant and resource locks. Database checks protect conflicts even when row policies hide existing bookings.
- Booking facts are immutable. Status changes, log entries and replacement bookings commit together. Logs are append-only with contiguous sequence numbers and nondecreasing event times.
- Published and retired form versions are immutable. Supported fields use per-tenant `REQUIRED`, `OPTIONAL` or `DISABLED` policies; optional modules are configurable.
- Passwords use Argon2id. SQLAlchemy binds query values; the domain transaction wrapper sanitizes database failures and engine parameter logging is disabled.
- Remote connections require certificate and hostname verification. Loopback encryption may be disabled explicitly for development only when the URL has an explicit loopback host and no host, host-address or service overrides.

## Integration responsibilities

The supplied HTTP layer implements request authentication, persistent session expiry and revocation, tenant authorization, bounded authentication attempts and password changes. Integrations must use safe credential storage and logging, output escaping, CSRF protection where applicable, private invitation delivery and an account-ownership verification process for operator recovery. Do not return raw database exceptions from administrative commands or custom integration code.

Protect secrets with a secret manager or restricted environment configuration. Apply database patches, restrict network access, use encrypted backups and verify restoration. An ORM does not guarantee application security; these controls and the database trust boundary still apply.

## Validation limits

The application validates supported JSON Schema Draft 2020-12 forms before profile and booking writes. References must resolve to nonrecursive local JSON Pointers; remote retrieval, percent-encoded fragments, nested schema identifiers and nested dialect declarations are unsupported. Native database checks enforce a subset of form and field rules; direct SQL callers must not assume they perform every application-level JSON Schema check. Use the domain API for writes.

JSON payloads must be objects with string keys, finite numbers and JSON-compatible values. Payloads are limited to 256 KiB and 32 nesting levels. Expanded schema traversal is limited to 4,096 steps; response validation is limited to 10,000 keyword evaluations and a 250 ms cooperative time budget. Patterns are limited to 2,048 characters and use a 50 ms match timeout. These bounds may reject complex forms even when their serialized size fits the storage limit. Use patterns compatible with both application and PostgreSQL validation. General text fields are limited to 2,048 characters and descriptions to 8,192. Monetary amounts use `NUMERIC(18,2)`. A service duration plus buffer may not exceed 10,080 minutes. Calendar calculations use UTC instants and IANA time zones; ambiguous or nonexistent local schedule boundaries are rejected.

## Reporting a vulnerability

Use the repository's private vulnerability reporting feature when enabled, or contact its maintainers privately. Do not publish credentials, customer records or an exploit against a live deployment in a public issue.


## HTTP trust boundary

The HTTP API accepts bearer tokens with fixed RS256 validation and an explicit verification-key allowlist. It checks active database membership for each tenant transaction and obtains roles from the server. Key material, connection secrets and production origins are externally configured; docs and CORS are disabled by default. See [API security behavior](docs/api.md#authentication-and-authorization).

Explicit DTOs prevent mass assignment and omit password hashes and internal actor identities. Handler-owned transactions commit before HTTP success. JSON bodies, nesting, authentication attempts and password-hash concurrency are bounded. Error responses omit raw validation inputs, SQL and internal exception details. The [container perimeter](docs/deployment.md#runtime-and-perimeter) adds TLS and request limits. Production deployments must plan shared rate limits, key rotation and backups.

Invitations can be issued only by business administrators and carry single-use, expiring opaque credentials stored as digests. Adding an existing global account requires its current password and never resets it. Refresh tokens rotate atomically; reuse revokes the session family. Access tokens are checked against current session state on every protected request. Password changes and operator recovery revoke all of the account's business sessions. Migration `0002` introduces this persistent state: access tokens issued before the upgrade cannot authenticate without a matching session, so existing clients must log in again.
