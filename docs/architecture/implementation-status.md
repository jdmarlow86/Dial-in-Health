# Dial-In Health — Implementation status

## Milestone 4: database security foundation

Committed to `feature/backend-foundation`:

- Separate PostgreSQL bootstrap, migration, and runtime roles in local Docker Compose.
- Migration service runs Alembic using `dialin_migrator`; API uses `dialin_app`.
- Runtime role is configured as non-superuser and NO BYPASSRLS.
- Runtime role receives SELECT on initial domain tables and INSERT-only access to audit events.
- PostgreSQL RLS policies scope organizations and tenant-owned records using transaction-local organization context.
- Composite tenant-aware foreign keys bind intake submissions to same-organization patients and forms.
- Patient account links carry organization scope and a same-tenant patient reference.
- PostgreSQL integration tests cover two-tenant visibility, cross-tenant reference rejection, runtime role attributes, and audit write restrictions.
- GitHub Actions workflow provisions PostgreSQL, applies migrations, and runs unit/integration tests.
- Docker image includes Alembic configuration and migration scripts.

## Verification status

The CI workflow is committed but its execution result has not yet been inspected. The migrations and PostgreSQL integration tests have not been run in this development session. Do not treat the security controls as verified until the workflow passes and an independent review is complete.

## Important remaining work

- Review CI results and fix any migration or test failures.
- Add complete negative tests for every tenant-owned table and RLS policy.
- Add tests for transaction pooling and request/session cleanup.
- Implement narrowly scoped write permissions and service-layer authorization before adding CRUD endpoints.
- Add patient-side RLS policy design tied to verified patient account links.
- Add organization provisioning and membership administration.
- Review role ownership, default privileges, secrets handling, backups, and cloud deployment.
- Complete a HIPAA Security Rule risk analysis, required BAAs, operational safeguards, and independent security testing before real PHI.

## Release boundary

No real PHI should be entered or stored. This remains a development scaffold and is not represented as HIPAA compliant or production-ready.
