import assert from 'node:assert/strict'
import test from 'node:test'
import { setTimeout as delay } from 'node:timers/promises'
import { Pool } from 'pg'

const base = process.env.AUTH_TEST_URL
const mailBase = process.env.AUTH_TEST_MAIL_URL

test('account lifecycle, API tokens, CSRF, private places and configured email recovery', { skip: !base }, async (t) => {
  const origin = base!
  const requestBase = process.env.AUTH_TEST_REQUEST_URL ?? origin
  const ids: string[] = []
  if (process.env.AUTH_DATABASE_URL) {
    const pool = new Pool({ connectionString: process.env.AUTH_DATABASE_URL, max: 1 })
    t.after(async () => {
      try {
        await pool.query('DELETE FROM saved_places WHERE user_subject=ANY($1::text[])', [ids])
        await pool.query('DELETE FROM auth_sessions WHERE "userId"=ANY($1::text[])', [ids])
        await pool.query('DELETE FROM auth_accounts WHERE "userId"=ANY($1::text[])', [ids])
        await pool.query('DELETE FROM auth_users WHERE id=ANY($1::text[])', [ids])
      } finally { await pool.end() }
    })
  }
  function callbackURL(url: string) {
    const parsed = new URL(url)
    assert.equal(parsed.origin, origin)
    return requestBase + parsed.pathname + parsed.search
  }
  const password = 'Test-only password 93847'
  const nextPassword = 'Changed test password 93847'
  const email = `trial-${Date.now()}@droplet.test`
  async function request(path: string, body?: unknown, cookie = '', token = '', headers: Record<string, string> = {}, retries = 2): Promise<Response> {
    const response = await fetch(requestBase + path, { method: body === undefined ? 'GET' : 'POST', headers: {
      ...(body === undefined ? {} : { 'Content-Type': 'application/json', Origin: origin }),
      ...(cookie ? { Cookie: cookie } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}), ...headers,
    }, body: body === undefined ? undefined : JSON.stringify(body), redirect: 'manual' })
    // Exercise production rate limits without turning a rapid test sequence into failures.
    if (response.status === 429 && retries > 0) {
      const seconds = Number(response.headers.get('retry-after') ?? 10)
      await delay((Number.isFinite(seconds) ? Math.min(Math.max(seconds, 1), 60) : 10) * 1000 + 100)
      return request(path, body, cookie, token, headers, retries - 1)
    }
    return response
  }
  const signup = await request('/auth/sign-up/email', { name: 'Trial User', email, password })
  assert.equal(signup.status, 200, await signup.clone().text())
  const account = await signup.json()
  ids.push(account.user.id)
  const cookie = signup.headers.getSetCookie().map(value => value.split(';')[0]).join('; ')
  assert.ok(cookie)
  assert.match(signup.headers.getSetCookie().join(';'), /HttpOnly/i)
  if (origin.startsWith('https://')) assert.match(signup.headers.getSetCookie().join(';'), /; Secure/i)
  const session = await request('/auth/get-session', undefined, cookie)
  assert.equal((await session.json()).user.id, account.user.id)
  const unauthorized = await request('/api/water/places')
  assert.equal(unauthorized.status, 401)
  const tokenResult = await request('/auth/token', undefined, cookie)
  assert.equal(tokenResult.status, 200, await tokenResult.clone().text())
  const { token } = await tokenResult.json()
  const me = await request('/api/auth/me', undefined, '', token)
  assert.equal(me.status, 200, await me.clone().text())
  assert.equal((await me.json()).subject, account.user.id)
  const csrf = await request('/auth/update-user', { name: 'Unwanted change' }, cookie, '', { Origin: 'https://other.example' })
  assert.equal(csrf.status, 403)
  const update = await request('/auth/update-user', { name: 'Updated User' }, cookie)
  assert.equal(update.status, 200)
  assert.equal((await (await request('/auth/get-session', undefined, cookie)).json()).user.name, 'Updated User')
  const places = await (await request('/api/discovery/search?q=M%C3%BCnchen')).json()
  // The endpoint contract uses "places"; a real city is copied to the isolated database.
  const place = places.places[0].id
  const saved = await fetch(requestBase + '/api/water/places/' + encodeURIComponent(place), { method: 'PUT', headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }, body: JSON.stringify({ isDefault: true }) })
  assert.equal(saved.status, 200, await saved.clone().text())
  assert.equal((await (await request('/api/water/places', undefined, '', token)).json()).length, 1)
  const second = await request('/auth/sign-up/email', { name: 'Other User', email: 'other-' + email, password })
  assert.equal(second.status, 200)
  ids.push((await second.json()).user.id)
  const secondCookie = second.headers.getSetCookie().map(value => value.split(';')[0]).join('; ')
  const secondToken = (await (await request('/auth/token', undefined, secondCookie)).json()).token
  assert.deepEqual(await (await request('/api/water/places', undefined, '', secondToken)).json(), [])
  const change = await request('/auth/change-password', { currentPassword: password, newPassword: nextPassword, revokeOtherSessions: true }, cookie)
  assert.equal(change.status, 200, await change.clone().text())
  assert.equal((await request('/auth/sign-in/email', { email, password })).status, 401)
  const login = await request('/auth/sign-in/email', { email, password: nextPassword })
  assert.equal(login.status, 200)
  const loginCookie = login.headers.getSetCookie().map(value => value.split(';')[0]).join('; ')
  assert.equal((await request('/auth/sign-out', {}, loginCookie)).status, 200)
  assert.equal(await (await request('/auth/get-session', undefined, loginCookie)).json(), null)
  if (!mailBase) return
  assert.equal((await request('/auth/request-password-reset', { email, redirectTo: origin + '/login' })).status, 200)
  const messages = await (await fetch(mailBase! + '/api/v1/messages')).json()
  const message = messages.messages.find((item: { To: { Address: string }[] }) => item.To.some(to => to.Address === email))
  assert.ok(message, 'Reset email was captured')
  const mail = await (await fetch(mailBase! + '/api/v1/message/' + message.ID)).json()
  const resetURL = mail.Text.match(/https?:\/\/[^\s]+/)?.[0]
  assert.ok(resetURL)
  const callback = await fetch(callbackURL(resetURL), { redirect: 'manual' })
  const resetToken = new URL(callback.headers.get('location')!).searchParams.get('token')
  assert.ok(resetToken)
  assert.equal((await request('/auth/reset-password', { token: resetToken, newPassword: password })).status, 200)
  assert.equal((await request('/api/auth/me', undefined, '', token)).status, 401,
    'Password recovery must immediately revoke previous API tokens')
  assert.equal((await request('/auth/reset-password', { token: resetToken, newPassword: nextPassword })).status, 400)
  const recoveredLogin = await request('/auth/sign-in/email', { email, password })
  assert.equal(recoveredLogin.status, 200)
  const recoveredCookie = recoveredLogin.headers.getSetCookie().map(value => value.split(';')[0]).join('; ')
  const newEmail = 'changed-' + email
  assert.equal((await request('/auth/change-email', { newEmail, callbackURL: origin + '/account' }, recoveredCookie)).status, 200)
  const emailMessages = await (await fetch(mailBase! + '/api/v1/messages')).json()
  const verification = emailMessages.messages.find((item: { To: { Address: string }[] }) => item.To.some(to => to.Address === newEmail))
  assert.ok(verification, 'Email change verification was captured')
  const verificationMail = await (await fetch(mailBase! + '/api/v1/message/' + verification.ID)).json()
  const verificationURL = verificationMail.Text.match(/https?:\/\/[^\s]+/)?.[0]
  assert.ok(verificationURL)
  const verified = await fetch(callbackURL(verificationURL), { redirect: 'manual' })
  assert.ok([200, 302].includes(verified.status), await verified.clone().text())
  assert.equal((await request('/auth/sign-in/email', { email: newEmail, password })).status, 200)
})
