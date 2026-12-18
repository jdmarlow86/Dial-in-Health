# Dial-In Health API foundation

Development scaffold only. Do not use for real patient information.

## Local stack and database roles

The root Docker Compose stack initializes PostgreSQL with a local bootstrap superuser, creates two separate login roles, applies Alembic migrations as `dialin_migrator`, and runs FastAPI as `dialin_app`.

- `dialin_migrator`: owns schema objects and runs migrations; never used by the API.
- `dialin_app`: non-superuser, NO BYPASSRLS, read-only access to initial domain tables, plus INSERT-only access to audit events.
- `postgres`: local bootstrap role only; never used by the API.

Example passwords are for local development only. Set `POSTGRES_BOOTSTRAP_PASSWORD`, `DIALIN_MIGRATOR_PASSWORD`, and `DIALIN_APP_PASSWORD` before starting a shared environment. The init scripts run only when PostgreSQL initializes a fresh data volume. To rebuild a disposable local database from scratch, stop the stack and remove its volume; this permanently deletes local database data.

```bash
docker compose up --build
```

The API listens at `http://localhost:8000`; OpenAPI docs at `/docs`.

## Migrations and tests

Migrations run automatically in the one-shot `migrate` service using the migrator role. To run manually from the backend directory, set `DATABASE_URL` to a migrator connection and run:

```bash
alembic upgrade head
pytest
```

PostgreSQL RLS integration tests are opt-in and require two disposable test database URLs:
`DIALIN_TEST_MIGRATOR_DATABASE_URL` and `DIALIN_TEST_APP_DATABASE_URL`.
Never point these variables at production or a database containing real patient information.

## Tenant isolation

Clinic requests require a verified workforce token and an `X-Organization-ID` header. The organization ID is untrusted until an active membership is verified. The request sets transaction-local `app.current_organization_id`; RLS policies restrict organization and tenant-owned rows. The runtime role must never be a superuser or have BYPASSRLS.

Composite foreign keys bind submissions to patients and forms within the same organization. Patient-account links carry an organization ID and a same-tenant composite patient foreign key.

## Audit event protection

The audit writer records actor, organization, action, resource type, resource identifier, and timestamp, without arbitrary clinical metadata. The runtime role has SELECT and INSERT only on audit events. Database triggers reject UPDATE, DELETE, and TRUNCATE. This is defense in depth, not tamper-proof storage against privileged database administrators.

## Remaining release gates

Organization provisioning and membership lifecycle APIs, patient-specific access policies, full write-path permissions, login flows, encryption and key management, secure cloud deployment, backups, monitoring, incident response, external security review, and HIPAA risk analysis remain outstanding. No PHI should be entered or stored. This project is not represented as HIPAA compliant.


## Patient intake workflow (Milestone 5 development)

The patient portal uses the separate patient OIDC realm. A patient request must include
`X-Organization-ID` and resolve to exactly one verified `patient_account_links`
record for that issuer-scoped account subject. The patient record is not created or
linked by the intake submission endpoint.

Patient endpoints:

- `GET /patient/intake/forms` — list active clinic forms.
- `GET /patient/intake/forms/{form_id}` — retrieve an active form definition.
- `POST /patient/intake/submissions` — validate and submit answers for the linked patient.
- `GET /patient/intake/submissions` — view that patient's own submissions and status.

Clinic endpoints require an active workforce membership and `X-Organization-ID`:

- `POST /clinic/intake/forms` — create a new draft version (clinic_admin only).
- `POST /clinic/intake/forms/{form_id}/activate` — activate a draft version (clinic_admin only).
- `GET /clinic/intake/submissions` — review submissions (clinic_admin, clinician, front_desk).
- `PATCH /clinic/intake/submissions/{submission_id}` — update review status with an audited transition.

Form definitions are restricted to a small allowlist of field types; arbitrary HTML,
scripts, and client-defined validation rules are not accepted. Used form versions are
not edited in place: create a new version instead. Submission answers are validated
against the stored form definition. Review status transitions are constrained.

The database migration adds separate patient/workforce RLS policies and narrow
write grants. Patient submissions are insert-only through the patient access mode;
workforce users may update only review columns. Audit rows remain append-only.
File uploads are intentionally not implemented in this milestone.

**Important:** this remains a development prototype. The patient account-link verification
process, secure session lifecycle, CSRF/rate limiting, operational security controls,
formal privacy review, HIPAA risk analysis, BAAs, cloud key management, and independent
security assessment are not complete. Use synthetic data only; do not enter PHI.
