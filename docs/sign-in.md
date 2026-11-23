# Droplet sign-in

Droplet uses the `droplet` Keycloak realm and the public `droplet-frontend` client. The map and readings are public. A protected action opens a dialog. Continuing with a Droplet account opens the themed login page, where a user can also register or recover their password. Choosing a social provider starts its Keycloak broker flow directly.

## Edit a profile

Open **Account** in Droplet to edit your name and email. Droplet reads the fields and their edit permissions from Keycloak and submits changes using your own session. The realm controls whether you can change your username. **Password and security** opens Keycloak’s credential settings in a separate tab.

## Register Google and GitHub

Register separate development and production applications. Use a Google **Web application** OAuth client and a GitHub **OAuth App**. In the Keycloak admin console, select the **droplet** realm, open **Identity providers**, and choose **Google** or **GitHub**. Keep the aliases exactly as shown below. Copy the **Redirect URI** from the provider screen into the provider registration.

| Alias | Local callback | Jarvis callback |
| --- | --- | --- |
| `google` | `http://localhost:18080/realms/droplet/broker/google/endpoint` | `https://droplet.oguzkabasakal.com/auth/realms/droplet/broker/google/endpoint` |
| `github` | `http://localhost:18080/realms/droplet/broker/github/endpoint` | `https://droplet.oguzkabasakal.com/auth/realms/droplet/broker/github/endpoint` |

1. Set up Google's consent screen and authorized redirect URI. For GitHub, enter the callback under **Authorization callback URL**. Use the credentials from the matching environment.
2. Enter the client ID and client secret in the Keycloak provider settings and enable the provider. Keep the default first-login flow so Keycloak can ask users to verify ownership when linking an existing account. Keep provider secrets in Keycloak.
3. In the API environment, set `KEYCLOAK_SOCIAL_PROVIDERS=google,github`, or just the alias that is ready. Locally this is `.env.local`. On Jarvis use the backend environment file. Restart the API and reload Droplet. The public `/api/auth/config` response contains only the enabled aliases. With the list empty, both buttons are labeled **Coming soon** and account sign-in is available.
4. Test each button in a signed-out browser. Save a city while viewing a reading, choose a provider and complete sign-in. Check that Droplet returns to that reading and shows the saved city. On first sign-in Keycloak can prompt for a profile or account linking.

[Keycloak provider configuration](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker)

## Build and select the theme

The Keycloakify login theme in `frontend/theme` imports Droplet's design tokens, Geist font, theme preference component, icons and button styles. It uses Keycloak's localized forms for sign-in, registration, recovery and account linking. A separate theme build keeps these screens out of the map application bundle.

Run these commands from the repository root to rebuild the local image and recreate just Keycloak using its existing volume.

```sh
podman build -f infrastructure/keycloak.Dockerfile -t localhost/droplet-keycloak:v2 .
podman compose --env-file .env.local up -d --force-recreate --no-deps keycloak
```

A fresh realm import selects the **droplet** login theme automatically. For an existing realm, open **Realm settings → Themes**, select **droplet** for **Login theme**, and save. Startup realm imports skip an existing realm. This change preserves account identities and saved places.

The Jarvis Keycloak Quadlet uses the same image tag. Build or load the image on Jarvis before restarting its service and select the theme on its existing realm. The container build supplies Maven. For a standalone JAR on a workstation with Maven, Java, Node.js and Bun installed, run `bun install --frozen-lockfile` and `bun run build:theme` from `frontend`. The artifact is `frontend/theme/dist_keycloak/droplet-login.jar`.
