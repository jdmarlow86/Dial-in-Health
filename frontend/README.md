# Portal prototypes

This directory contains the first visual and interaction prototypes for Dial-In Health.

## Screens

- \`patient/index.html\` — patient-facing intake flow.
- \`staff/index.html\` — clinic-facing intake review dashboard.

The repository root \`index.html\` links to both screens.

## Run locally

Open the root \`index.html\` in a modern browser, or serve the repository with any simple static web server.

## Important safety boundary

These are static, client-side prototypes. They do not authenticate users, connect to a backend, transmit submissions, or persist entered information. All staff dashboard records are fictional. Do not enter real patient, medical, insurance, or other sensitive information.

These prototypes are not a HIPAA-compliant service and must not be used for real clinical operations.

## Next implementation steps

1. Review the workflows and visual hierarchy with representative clinic staff using only the prototype.
2. Finalize intake field requirements and clinic-specific configuration.
3. Design the API and database contracts.
4. Implement secure identity, organization isolation, audit logging, and server-side validation before any real data is handled.
