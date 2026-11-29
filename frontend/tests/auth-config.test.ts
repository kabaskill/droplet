import assert from "node:assert/strict"
import { afterEach, test } from "node:test"
import { fetchAuthConfig } from "../src/features/auth/auth-config.ts"

const originalFetch = globalThis.fetch
const config = {
  authMode: "keycloak",
  clientId: "droplet-frontend",
  realm: "droplet",
  url: "https://identity.example/auth",
  providers: ["github", "unknown"],
}
afterEach(() => {
  globalThis.fetch = originalFetch
})

function respond(payload: unknown, status = 200) {
  globalThis.fetch = async (input) => {
    assert.equal(input, "/api/auth/config")
    return new Response(JSON.stringify(payload), { status })
  }
}

test("uses runtime configuration and only supported providers", async () => {
  respond(config)
  assert.deepEqual(await fetchAuthConfig(), {
    ...config,
    providers: ["github"],
  })
})
test("preserves explicitly configured demo mode", async () => {
  respond({ ...config, authMode: "demo" })
  assert.equal((await fetchAuthConfig()).authMode, "demo")
})
test("rejects unavailable configuration instead of using baked-in settings", async () => {
  respond({}, 503)
  await assert.rejects(fetchAuthConfig(), /503/)
})
test("rejects incomplete and invalid runtime configuration", async () => {
  for (const payload of [
    null,
    {},
    { ...config, authMode: "other" },
    { ...config, realm: "" },
    { ...config, url: "javascript:alert(1)" },
  ]) {
    respond(payload)
    await assert.rejects(fetchAuthConfig())
  }
})
