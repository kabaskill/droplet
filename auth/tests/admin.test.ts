import assert from 'node:assert/strict'
import test from 'node:test'
import { randomUUID } from 'node:crypto'
import { Pool } from 'pg'
import { setTimeout as delay } from 'node:timers/promises'

const base = process.env.AUTH_TEST_URL

test('admin authorization, disable/revoke enforcement, audit and self protection', { skip: !base || !process.env.AUTH_DATABASE_URL }, async () => {
  const pool = new Pool({ connectionString: process.env.AUTH_DATABASE_URL, max: 1 })
  const ids: string[] = []
  const password = randomUUID() + 'test!'
  async function request(path: string, body?: unknown, cookie='', token='', tries=2): Promise<Response> {
    const response = await fetch((process.env.AUTH_TEST_REQUEST_URL ?? base!) + path, { method: body === undefined ? 'GET' : 'POST', headers: {
      ...(body === undefined ? {} : { 'Content-Type':'application/json', Origin:base! }),
      ...(cookie ? { Cookie:cookie } : {}), ...(token ? { Authorization:'Bearer '+token } : {}),
    }, body:body === undefined ? undefined : JSON.stringify(body) })
    if (response.status===429 && tries) { await delay(11000); return request(path,body,cookie,token,tries-1) }
    return response
  }
  async function account(name: string) {
    const response=await request('/auth/sign-up/email',{email:`admin-check-${name}-${randomUUID()}@droplet.test`,name,password})
    assert.equal(response.status,200,await response.clone().text())
    const data=await response.json();ids.push(data.user.id)
    return { id:data.user.id,cookie:response.headers.getSetCookie().map(value=>value.split(';')[0]).join('; ') }
  }
  try {
    const operator=await account('operator')
    const member=await account('member')
    await pool.query('UPDATE auth_users SET role=$1 WHERE id=$2',['admin',operator.id])
    assert.equal((await request('/auth/admin/list-users?limit=20')).status,403)
    assert.equal((await request('/auth/admin/list-users?limit=20',undefined,member.cookie)).status,403)
    assert.equal((await request('/auth/admin/list-users?limit=20',undefined,operator.cookie)).status,200)
    assert.equal((await request('/auth/admin/set-role',{userId:member.id,role:'admin'},operator.cookie)).status,200)
    assert.equal((await request('/auth/admin/list-users?limit=20',undefined,member.cookie)).status,200)
    assert.equal((await request('/auth/admin/set-role',{userId:member.id,role:'user'},operator.cookie)).status,200)
    assert.equal((await request('/auth/admin/list-users?limit=20',undefined,member.cookie)).status,403)
    const token=(await (await request('/auth/token',undefined,member.cookie)).json()).token
    assert.equal((await request('/api/auth/me',undefined,'',token)).status,200)
    assert.equal((await request('/auth/admin/ban-user',{userId:member.id},operator.cookie)).status,200)
    assert.equal((await request('/api/auth/me',undefined,'',token)).status,401,'Existing API JWT must stop immediately after disable')
    assert.equal((await request('/auth/admin/unban-user',{userId:member.id},operator.cookie)).status,200)
    assert.equal((await request('/api/auth/me',undefined,'',token)).status,401,'Unban must not resurrect revoked sessions')
    assert.equal((await request('/auth/admin/set-role',{userId:operator.id,role:'user'},operator.cookie)).status,400)
    assert.equal((await request('/auth/admin/ban-user',{userId:operator.id},operator.cookie)).status,400)
    assert.equal((await request('/auth/admin/impersonate-user',{userId:member.id},operator.cookie)).status,403)
    assert.equal((await request('/auth/admin/remove-user',{userId:member.id},operator.cookie)).status,403)
    const audit=await request('/auth/admin/audit',undefined,operator.cookie)
    assert.equal(audit.status,200)
    const entries=await audit.json()
    assert.ok(entries.some((entry:{actor_id:string;target_id:string;action:string;outcome:string})=>entry.actor_id===operator.id && entry.target_id===member.id && entry.action==='ban-user' && entry.outcome==='succeeded'))
    assert.ok(!JSON.stringify(entries).includes(token),'Audit must not contain session/API tokens')
    const guard = await pool.connect()
    try {
      await guard.query(`CREATE TEMP TABLE auth_users(id text,role text,banned boolean);
        INSERT INTO pg_temp.auth_users VALUES('only-admin','admin',false);
        CREATE TRIGGER test_last_admin BEFORE UPDATE OR DELETE ON pg_temp.auth_users
        FOR EACH ROW EXECUTE FUNCTION protect_last_auth_admin()`)
      await assert.rejects(guard.query("UPDATE pg_temp.auth_users SET role='user'"), /last active administrator/)
      await assert.rejects(guard.query("DELETE FROM pg_temp.auth_users"), /last active administrator/)
      await guard.query("INSERT INTO pg_temp.auth_users VALUES('another-admin','admin',false)")
      await guard.query("UPDATE pg_temp.auth_users SET role='user' WHERE id='only-admin'")
    } finally {
      await guard.query('DROP TABLE IF EXISTS pg_temp.auth_users')
      guard.release()
    }

  } finally {
    if (ids.length) {
      await pool.query('DELETE FROM auth_sessions WHERE "userId"=ANY($1::text[])',[ids])
      await pool.query('DELETE FROM auth_accounts WHERE "userId"=ANY($1::text[])',[ids])
      await pool.query('DELETE FROM auth_users WHERE id=ANY($1::text[])',[ids])
    }
    await pool.end()
  }
})
