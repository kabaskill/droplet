# Sign-in and accounts

Public browsing, readings, history and assessments do not require an account. Better Auth provides email/password registration, cookie sessions and account management through the same-origin `/auth` path. The React app owns the sign-in and account forms.

```mermaid
sequenceDiagram
    participant Browser
    participant Auth as Better Auth
    participant API as FastAPI
    participant DB as PostgreSQL
    Browser->>Auth: Register or sign in
    Auth->>DB: Store user and session
    Auth-->>Browser: HttpOnly session cookie
    Browser->>Auth: Request short-lived API token
    Auth-->>Browser: EdDSA JWT with session ID
    Browser->>API: Private request with bearer token
    API->>API: Validate signature, issuer, audience and expiry
    API->>DB: Check active session and account
    API-->>Browser: Data scoped to authenticated subject
```

## Sessions and private data

Better Auth runs as a small Node 24 service with a two-connection PostgreSQL pool. Its tables are `auth_users`, `auth_accounts`, `auth_sessions`, `auth_verifications`, `auth_jwks` and `auth_admin_audit`. Passwords are hashed by Better Auth; passwords and session tokens are never written to audit entries.

Sessions expire after seven days and are renewed after one day of activity. The browser requests five-minute Ed25519 JWTs for private FastAPI requests. The API requires `sub`, `sid`, `iss`, `aud`, `iat` and `exp`, verifies the configured issuer and `droplet-api` audience, and checks the session/account in PostgreSQL on every private request. Disabling an account or revoking a session therefore invalidates its API access immediately, even before JWT expiry.

Cookies are HttpOnly and Secure on the public HTTPS deployment. State-changing auth requests validate the trusted origin. The public proxy must preserve the external host and HTTPS scheme. Keep `BETTER_AUTH_URL` and `AUTH_ISSUER` consistent; `AUTH_JWKS_URL` is an internal address, not the browser-facing issuer. API tokens stay in application memory.

`AUTH_MODE=demo` uses a shared development identity and must not be used on public deployments. Other values select Better Auth. Saved places are keyed by the authenticated subject, never a user ID supplied by the browser.

## Profile, passwords and email

Account has independent name and email fields and an embedded password visibility control. Users can change their password by providing the current one. Email changes and password recovery require a configured SMTP transport and sender, plus `AUTH_EMAIL_ENABLED=true` in the API configuration. Registration and ordinary password sign-in work without email delivery; registration does not currently require verification.

The public deployment currently has account email disabled. The isolated test environment sends recovery and email-change messages to Mailpit. Mailpit captures test messages; it is not production inbox delivery. SMTP delivery, recovery alternatives and monitoring remain future work.

## Administration

Administrators open `/admin` directly; the sidebar does not advertise it. Hiding navigation is only a presentation choice: server-side checks protect every administration endpoint. The panel supports user search, role changes, disabling/reactivating accounts and session revocation. Actions are audited, self-lockout is blocked and a database trigger protects the last active administrator. User deletion, impersonation and unrestricted password setting are disabled.

Grant the first administrator only after the account exists:

```sh
podman exec droplet-auth node src/admin.ts existing-account@example.com
```

See [configuration](configuration.md), [testing](testing.md), [auth service](../auth/src/auth.ts) and [API verification](../backend/auth/session.py).
