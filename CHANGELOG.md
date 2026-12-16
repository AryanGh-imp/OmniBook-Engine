# Changelog

## Unreleased

### Fixed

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
- Add the security policy, Contributor Covenant code of conduct, release and upgrade guide, issue templates and pull-request checklist.
- Document migration `0004` and the active-business runtime boundary.

### Development

- Pin the local mise Python and uv toolchain and preserve the selected Python version in the CI matrix.
- Add `.editorconfig`, Dependabot configuration and a non-overwriting local JWT key generator.

Migration `0003` and `0004` are forward-only. The legacy membership POST remains available as a deprecated operation returning 422 with an invitation requirement. Package version remains `0.1.0`.
