import assert from "node:assert/strict"
import { afterEach, test } from "node:test"
import { recordCityVisit } from "../src/services/city-visits.ts"

const originalFetch = globalThis.fetch
const originalStorage = Object.getOwnPropertyDescriptor(
  globalThis,
  "sessionStorage"
)
afterEach(() => {
  globalThis.fetch = originalFetch
  if (originalStorage)
    Object.defineProperty(globalThis, "sessionStorage", originalStorage)
  else Reflect.deleteProperty(globalThis, "sessionStorage")
})

test("selections reuse an anonymous session and send no credentials", () => {
  const values = new Map<string, string>()
  Object.defineProperty(globalThis, "sessionStorage", {
    configurable: true,
    value: {
      getItem: (key: string) => values.get(key),
      setItem: (key: string, value: string) => values.set(key, value),
    },
  })
  const calls: RequestInit[] = []
  globalThis.fetch = async (input, init) => {
    assert.match(
      String(input),
      /^\/api\/discovery\/locations\/bkg%3Acity\/visit$/
    )
    calls.push(init!)
    return new Response(null, { status: 204 })
  }
  recordCityVisit("bkg:city")
  recordCityVisit("bkg:city")
  assert.equal(calls.length, 2)
  assert.equal(calls[0].method, "POST")
  assert.equal(calls[0].credentials, "omit")
  assert.equal(calls[0].body, calls[1].body)
  assert.match(JSON.parse(String(calls[0].body)).sessionId, /^[0-9a-f-]{36}$/)
  assert.ok(calls[0].signal instanceof AbortSignal)
})

test("blocked storage and network failures never interrupt selection", () => {
  Object.defineProperty(globalThis, "sessionStorage", {
    configurable: true,
    get() {
      throw new Error("denied")
    },
  })
  globalThis.fetch = async () => {
    throw new Error("offline")
  }
  assert.doesNotThrow(() => recordCityVisit("bkg:city"))
  Object.defineProperty(globalThis, "sessionStorage", {
    configurable: true,
    value: { getItem: () => crypto.randomUUID() },
  })
  assert.doesNotThrow(() => recordCityVisit("bkg:city"))
})
