# Changelog

## Unreleased

### Fixed

- Require invitation acceptance for membership creation, preserve account ownership, and enforce administrator permission for profile account-link changes.
- Revoke sessions permanently on business, membership or account deactivation, including inactive records during migration `0003`.
- Apply bounded standard-field validation before profile changes and provider bookings; roll back rejected contact and address commands locally.
- Reject invalid JSON Unicode, malformed CORS ports and datetime inputs for calendar dates; align reason limits and OpenAPI error envelopes with runtime behavior.
- Require an active business for every runtime transaction and reject datetime query values for availability dates.

### Packaging

- Include the MIT license in package metadata and distribution artifacts.

### Development

- Pin the local mise Python and uv toolchain and preserve the selected Python version in the CI matrix.

Migration `0003` is forward-only. The legacy membership POST remains available as a deprecated operation returning 422 with an invitation requirement. Package version remains `0.1.0`.
