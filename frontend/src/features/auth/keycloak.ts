import { useLocaleStore } from "@/i18n/locale-store"
import Keycloak from "keycloak-js"

import type { AuthConfig, SocialProvider } from "@/features/auth/auth-config"
import type { AuthUser, LoginIntent } from "@/features/auth/types"

let keycloak: Keycloak | null = null
let initialization: Promise<KeycloakSession> | null = null
let clientKey: string | null = null

type KeycloakSession = {
  pendingSave: string | null
  token: string | null
  user: AuthUser | null
}

function getClient(config: AuthConfig) {
  const nextClientKey = `${config.url}|${config.realm}|${config.clientId}`

  if (keycloak) {
    if (clientKey !== nextClientKey) {
      throw new Error(
        "Keycloak client configuration changed after initialization"
      )
    }

    return keycloak
  }

  keycloak = new Keycloak({
    clientId: config.clientId,
    realm: config.realm,
    url: config.url,
  })
  clientKey = nextClientKey

  return keycloak
}

function activeClient() {
  return keycloak
}

export async function initializeKeycloakSession(config: AuthConfig) {
  initialization ??= initializeClientSession(config).catch((error: unknown) => {
    initialization = null
    throw error
  })

  return initialization
}

async function initializeClientSession(
  config: AuthConfig
): Promise<KeycloakSession> {
  const client = getClient(config)
  // Keycloak validates the callback state and PKCE before this intent can run.
  const params = new URLSearchParams(window.location.hash.slice(1))
  const callbackState = params.get("state")
  let pendingSave: string | null = null
  try {
    const intent = JSON.parse(
      sessionStorage.getItem("droplet-save-after-login") ?? "null"
    )
    sessionStorage.removeItem("droplet-save-after-login")
    if (
      callbackState &&
      intent?.state === callbackState &&
      typeof intent.place === "string"
    )
      pendingSave = intent.place
  } catch {
    /* Sign-in also works with restricted storage. */
  }
  const authenticated = await client.init({
    checkLoginIframe: false,
    pkceMethod: "S256",
  })

  if (!authenticated) {
    return { token: null, user: null, pendingSave: null }
  }

  return { ...sessionFromToken(client), pendingSave }
}

function sessionFromToken(client: Keycloak) {
  const parsedToken = client.tokenParsed
  const token = client.token ?? null
  const givenName = parsedToken?.given_name
  const familyName = parsedToken?.family_name
  const tokenName = [givenName, familyName].filter(Boolean).join(" ").trim()
  const user: AuthUser = {
    email: parsedToken?.email,
    name:
      tokenName ||
      parsedToken?.name ||
      parsedToken?.preferred_username ||
      "Droplet",
    subject: client.subject ?? parsedToken?.sub ?? "keycloak-user",
  }

  return { token, user }
}

export async function loginWithKeycloak(
  config: AuthConfig,
  provider?: SocialProvider,
  intent?: LoginIntent
) {
  const url = await getClient(config).createLoginUrl({
    idpHint: provider,
    redirectUri: intent?.destination
      ? new URL(intent.destination, window.location.origin).href
      : window.location.href,
    locale: useLocaleStore.getState().locale,
  })
  try {
    if (intent?.savePlace) {
      sessionStorage.setItem(
        "droplet-save-after-login",
        JSON.stringify({
          place: intent.savePlace,
          state: new URL(url).searchParams.get("state"),
        })
      )
    } else {
      sessionStorage.removeItem("droplet-save-after-login")
    }
  } catch {
    /* The selected city remains in the return URL. */
  }
  window.location.assign(url)
}

export async function logoutFromKeycloak() {
  await activeClient()?.logout()
}

export async function openKeycloakAccount(config: AuthConfig) {
  const client = getClient(config)
  const accountUrl = createAccountUrl(client)

  if (!client.authenticated) return false
  try {
    await client.updateToken(30)
  } catch {
    return false
  }

  openExternalAccountPage(accountUrl)
  return true
}

function createAccountUrl(client: Keycloak) {
  const accountUrl = new URL(
    client.createAccountUrl({
      redirectUri: window.location.href,
    })
  )

  accountUrl.searchParams.set("scope", "openid profile email")
  accountUrl.searchParams.set("kc_locale", useLocaleStore.getState().locale)

  return accountUrl.toString()
}

function openExternalAccountPage(accountUrl: string) {
  window.open(accountUrl, "_blank", "noopener,noreferrer")
}

export async function refreshKeycloakToken() {
  const client = activeClient()

  if (!client?.authenticated || !client.token) {
    return null
  }

  await client.updateToken(30)

  return client.token ?? null
}
