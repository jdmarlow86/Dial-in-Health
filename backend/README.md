# Dial-In Health API foundation

Development scaffold only. Do not use for real patient information.

## Included

- FastAPI liveness and database-readiness endpoints.
- SQLAlchemy models and initial Alembic schema migration.
- Separate patient and workforce OIDC JWT verification dependencies.
- Minimal identity introspection endpoints. No patient records or intake data endpoints exist.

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

## Identity provider configuration

Configure independent trusted providers using the variables in `.env.example`. Patient and workforce realms each require a distinct issuer, audience, and JWKS endpoint. Tokens are verified for RS256 signature, issuer, audience, expiration, and subject. JWKS URLs must be controlled by deployment configuration.

The identity routes return only verified realm and subject. A valid workforce token does not by itself grant clinic access; organization membership and role checks are a separate authorization step.

## Not production-ready

Provider login flows, membership authorization, PostgreSQL Row-Level Security, audit write protections, encryption, backups, security monitoring, incident response, and deployment controls remain outstanding. The initial migration must be tested against disposable PostgreSQL and reviewed before use. No PHI should be entered or stored. This project is not represented as HIPAA compliant.
