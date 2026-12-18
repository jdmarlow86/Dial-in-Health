# Dial-In Health — Technical Blueprint v1

## Product direction

Dial-In Health is a cloud-hosted, modular healthcare platform initially intended for community health centers and small independent practices. It begins as a companion to existing EHR systems and is designed to evolve toward independent EHR capabilities.

## Product decisions

- Separate patient and workforce account realms.
- Separate patient, clinic workforce, and platform administration applications.
- Hybrid branding: Dial-In Health platform identity with configurable clinic branding.
- Modular monolith initially; avoid premature microservices.
- Multi-tenant data architecture with organization isolation.
- Initial milestone: patient intake and clinic administration using synthetic data only.

## Application boundaries

1. Patient portal: patient registration, intake, document submission, and future patient-facing services.
2. Clinic workspace: intake review and future clinical/administrative workflows.
3. Platform administration: organization onboarding, tenant configuration, branding, and platform operations.

Patient and workforce identities must not share authentication realms or implicit privileges. A person who has both roles must use separately authorized identities or explicitly linked accounts with independent sessions and authorization checks.

## Initial technology choices

- Frontend: HTML, CSS, JavaScript for the first prototype.
- Backend: Python and FastAPI.
- Persistence: PostgreSQL with SQLAlchemy 2 and Alembic migrations.
- API contract: OpenAPI.
- Identity: OIDC-compatible provider; do not store local passwords in application tables.
- Interoperability: HL7 FHIR R4 as a target exchange standard; map only after partner-specific capability validation.
- Packaging: Docker.
- Testing: Pytest.

## Multi-tenancy

Every tenant-owned record must carry an organization identifier. Authorization must derive tenant scope from a verified workforce identity and server-side membership, never from a client-supplied organization identifier alone. PostgreSQL Row-Level Security should provide defense in depth. Cross-tenant tests are release blockers.

Patient identity is separate from organization-specific medical record numbers. Matching and linking patient identities requires a verified workflow and must not rely on name or date of birth alone.

## Audit and provenance

Record actor, organization, action, resource type, resource identifier, and timestamp for sensitive operations. Audit events must be protected from ordinary modification and must not contain credentials, tokens, or unnecessary clinical content. Imported and changed information must retain source and provenance.

## Security and deployment gates

No real PHI until a documented HIPAA Security Rule risk analysis, appropriate BAAs, access policies, encryption, secure backups, incident response, monitoring, workforce procedures, and independent security testing are in place. A prototype or encrypted database alone does not establish HIPAA compliance.

## Integration strategy

Use an adapter boundary for external EHRs. Begin with documented, authorized interfaces and partner sandbox testing. Do not assume a NextGen API or FHIR capability is available without confirming the clinic's product edition, configuration, contract, and permissions. Keep Dial-In Health's canonical data model independent of any one EHR.

## First release scope

- Patient-facing intake experience.
- Workforce intake queue and administrative review.
- Organization configuration and branding.
- Synthetic data only.
- No diagnosis, prescribing, clinical decision support, billing, or production EHR replacement in the first release.
