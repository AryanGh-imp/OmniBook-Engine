# Technology stack

This document is the authoritative technology decision for OmniBook Engine. It supersedes conflicting technology recommendations in earlier planning material.

## Repository scope

These selections apply to **OmniBook Engine**, the backend repository. The user interface is developed separately as **OmniBook** and integrates through the Engine HTTP API. The UI framework is selected in that project. Backend domain rules, data access, migrations, authentication and RBAC stay in Engine; the OpenAPI contract defines the integration boundary. See [architecture](architecture.md#project-boundaries).

| Area | Selected technologies | Responsibilities |
| --- | --- | --- |
| Backend | Python, FastAPI, Pydantic | Application services, HTTP endpoints, request and response validation |
| Database | PostgreSQL, SQLAlchemy 2.x, Alembic | Persistent storage, ORM and SQLAlchemy statements, versioned schema changes |
| Development | uv, Hatchling, Ruff, mypy, Pytest, HTTPX | Environment and dependency management, package builds, linting and formatting, static typing, tests, HTTP integration tests |
| Security | Argon2id, JWT, RBAC | Password hashing, signed access tokens, role-based authorization |
| Deployment | Docker, Docker Compose, GitHub Actions, Nginx | Container images, service orchestration, automated checks and delivery, reverse proxy |

## Implementation status

The current package implements SQLAlchemy persistence, Alembic migrations, the booking domain, Argon2id password hashing and database-backed RBAC. Hatchling builds the package; Ruff and Pytest support verification. The development extra includes mypy and HTTPX. uv is the selected development workflow.

FastAPI endpoints, Pydantic request/response models, JWT token issuance and verification, HTTPX endpoint tests, container definitions, GitHub Actions workflows and Nginx configuration belong to the API and deployment implementation milestones. Their selection does not imply that these features are already available in this package.

SQLAlchemy uses psycopg 3 as its PostgreSQL driver. Direct driver APIs are not part of the application architecture. Database-native constraints, policies and functions remain versioned Alembic assets.

## Security integration

The API must validate JWT signature, an explicit algorithm allowlist, expiry, issuer and audience before establishing a principal. Role and tenant authorization remains server-controlled and must reflect active membership. JWT is a token format; it does not replace RBAC or the database trust boundary. Key storage, rotation and token invalidation must be designed when implementing the API.

Nginx will proxy requests to FastAPI; the database and migration credentials must remain private to their respective services. Deployment configuration must use external secrets rather than committed credentials.
