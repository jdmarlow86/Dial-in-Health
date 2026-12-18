# Dial-In Health portal prototypes

## Patient portal

`patient/index.html` is the first API-connected patient intake client. It can:

- Connect with a temporary patient OIDC access token for localhost-only development.
- List active clinic intake forms and retrieve their versioned field definitions.
- Render supported text, long-text, date, boolean, and select questions.
- Submit validated responses to the patient intake API.
- Display the patient's own submission statuses.

The access token is held only in page memory and cleared on disconnect or reload. The client sends it as a Bearer token and sends the selected clinic UUID in `X-Organization-ID`. It does not save answers or tokens to browser storage.

For a hosted deployment, provide a clinic-controlled OIDC integration that exposes:

```js
window.DIALIN_CONFIG = {
  apiBaseUrl: "https://api.example.invalid",
  organizationId: "00000000-0000-4000-8000-000000000000"
};
window.DIALIN_AUTH = {
  getAccessToken: async () => "short-lived patient access token"
};
```

The example values are placeholders, not working credentials. The OIDC integration must obtain tokens through Authorization Code with PKCE, validate the configured issuer/audience, and handle refresh/logout securely. Do not embed client secrets in this static page. The backend must be configured with matching patient issuer, audience, and JWKS settings. The API's CORS allowlist must include the exact deployed portal origin using `CORS_ALLOWED_ORIGINS` (JSON array).

## Local development

Run the backend and serve the repository from localhost, for example with Python's static server:

```bash
python -m http.server 5500
```

Open `http://localhost:5500/frontend/patient/`. In the patient portal's Developer connection settings, supply the local API URL, a synthetic clinic organization UUID, and a short-lived patient token issued by a local test OIDC provider.

## Staff portal

`staff/index.html` remains a static visual prototype with fictional sample records. It is not yet connected to the clinic API.

## Safety boundary

Use synthetic data only. Do not enter real patient, medical, insurance, or other sensitive information. This prototype is not approved for clinical operations and is not represented as HIPAA compliant. Production use requires a configured identity provider, secure deployment, privacy and security review, and operational safeguards.
