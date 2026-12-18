# Dial-In Health API foundation

This is an early development scaffold, not a production healthcare service.

## Included

- FastAPI application with liveness and database-readiness endpoints.
- SQLAlchemy 2 models for organizations, workforce memberships, patients, intake forms, submissions, and audit events.
- PostgreSQL connection configuration through environment variables.
- Dockerfile and root-level local Docker Compose configuration.

## Run locally

From the repository root:

```bash
docker compose up --build
```

Then check:

- `http://localhost:8000/health/live`
- `http://localhost:8000/health/ready`
- `http://localhost:8000/docs`

The database is for local development only. The Compose credentials are intentionally local-only and must never be reused in a hosted environment.

## Current limitations

- No authentication or authorization is implemented.
- No patient-data API routes are implemented.
- No database migrations have been generated or applied.
- No tenant Row-Level Security policies have been installed.
- No encryption-at-application-layer or protected document storage is configured.
- No PHI should be entered, imported, or stored.

The SQLAlchemy models are an initial domain sketch. Before handling real data, add reviewed migrations, tenant isolation policies, validated identity integration, access controls, audit protections, backups, security testing, and a documented HIPAA risk analysis with appropriate vendor agreements.
