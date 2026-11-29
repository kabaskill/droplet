# Sign-in and accounts

The map, readings, history and assessments are public. Signing in enables saved/default places and account settings. There is no professional role or paid tier in the current app.

```mermaid
sequenceDiagram
    participant Browser
    participant API
    participant Keycloak
    Browser->>API: Read public auth configuration
    Browser->>Keycloak: Sign in with PKCE S256
    Keycloak-->>Browser: Validated callback and access token
    Browser->>API: Saved-place request with bearer token
    API->>API: Check signature, issuer, expiry and client identity
    API-->>Browser: Data for token subject only
```

## Session and private data

The defaults are realm `droplet` and public client `droplet-frontend`. `KEYCLOAK_PUBLIC_URL` is the browser-facing URL and token issuer base. `KEYCLOAK_URL` is the API's route to Keycloak keys. Both must refer to the same realm.

The browser uses Keycloak's JavaScript adapter, PKCE S256 and state validation. Access tokens are held in application memory. The API validates RS256 signatures, issuer, expiry, subject and the expected audience or authorized-party client. It does not trust a user ID supplied in a save request.

A pending save is retained in session storage with its login state and applied only after the matching callback succeeds. Restricted browser storage can prevent this convenience without preventing sign-in. Full reloads do not run a separate silent SSO check; choosing Sign in can reuse a Keycloak session.

`AUTH_MODE=demo` uses one shared demo identity. It is useful for local demonstrations, not per-user isolation. Unrecognized auth modes fall back to Keycloak.

## Profile and credentials

Account reads editable profile fields and their permissions from Keycloak, then submits changes using the user's session. Keycloak controls which fields can change. Password and security opens Keycloak's credential settings. Credentials are not stored in Droplet's observation database.

## Google and GitHub

Configure separate development and production provider applications. In Keycloak, add identity providers with aliases exactly `google` and `github`. Copy the callback URL from Keycloak to the provider registration. Local examples are:

```text
google: http://localhost:18080/realms/droplet/broker/google/endpoint
github: http://localhost:18080/realms/droplet/broker/github/endpoint
```

Store provider secrets in Keycloak. Set `KEYCLOAK_SOCIAL_PROVIDERS=google,github` only for configured providers, then restart the API. This setting controls advertised buttons; it does not configure the providers. Test account linking and the return-to-place/save flow before enabling a provider for users.

## Login theme

`frontend/theme` builds the Keycloakify theme using Droplet's tokens, font and shared controls. It stays outside the map application bundle.

```sh
podman build -f infrastructure/keycloak.Dockerfile -t localhost/droplet-keycloak:v2 .
podman compose --env-file .env.local up -d --force-recreate --no-deps keycloak
```

A fresh realm import selects the theme. Existing realms are not overwritten by startup import: choose **droplet** under **Realm settings → Themes → Login theme**. Preserve the realm and user subjects when rebuilding; saved places depend on those subjects.

For a standalone theme build, install the Node/Bun dependencies and Maven/Java toolchain, then run `bun run build:theme` in `frontend`. Output: `frontend/theme/dist_keycloak/droplet-login.jar`.

See [local setup](local-development.md) and [authentication code](../frontend/src/features/auth/keycloak.ts).
