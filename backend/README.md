# Dial-In Health API foundation

Development scaffold only. Do not use for real patient information.

## Included

- FastAPI liveness and database-readiness endpoints.
- SQLAlchemy models and Alembic migrations.
- Separate patient and workforce OIDC JWT verification dependencies.
- Workforce clinic membership authorization using issuer-namespaced subject keys.
- Transaction-local PostgreSQL tenant context and RLS policies for tenant-owned tables.
- Append-only audit-event database triggers and a minimal audit event writer.
- Protected `GET /clinic/context` endpoint returning only authorized clinic scope.

## Local development

From repository root:

```bash
docker compose up --build
```

After installing backend requirements, from `backend/` run:

```bash
alembic upgrade head
pytest
```

API docs: `http://localhost:8000/docs`.

## Tenant isolation requirements

Every clinic request must use a verified workforce token and an `X-Organization-ID` header. The organization ID is untrusted until an active membership is verified. The API then sets `app.current_organization_id` with PostgreSQL `set_config(..., true)`, which is transaction-local. RLS policies enforce that scope in the database.

The deployed application database role must not be a PostgreSQL superuser and must not have `BYPASSRLS`. Use a separate migration/owner role for schema changes. Do not run the web application as the schema owner. Verify this configuration in deployment tests.

Workforce account keys are namespaced with the OIDC issuer and subject. Identical subject strings from different identity providers are not treated as the same account.

## Audit event protection

The audit writer records actor, organization, action, resource type, resource identifier, and timestamp, and deliberately accepts no arbitrary metadata or clinical content. It flushes into the caller's transaction; the caller controls commit/rollback. Database triggers reject UPDATE, DELETE, and TRUNCATE. Production deployments should additionally grant the app role INSERT/SELECT only on audit_events, use protected backups, and monitor administrative access. This is defense in depth, not tamper-proof storage against database administrators.

## Not production-ready

Identity provider login flows, organization onboarding, role lifecycle administration, patient-specific access policies, composite tenant-aware foreign keys, secure deployment, encryption, backups, monitoring, incident response, and security review remain outstanding. Migrations and policies must be tested against disposable PostgreSQL using the same non-owner application role planned for deployment. No PHI should be entered or stored. This project is not represented as HIPAA compliant.
