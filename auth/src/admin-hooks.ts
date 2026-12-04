import { randomUUID } from 'node:crypto'
import type { Pool } from 'pg'
import { APIError, createAuthMiddleware, getAuthoritativeSessionFromCtx, isAPIError } from 'better-auth/api'

const reads = new Set(['/admin/list-users', '/admin/get-user', '/admin/list-user-sessions', '/admin/has-permission'])
const writes = new Set(['/admin/ban-user', '/admin/unban-user', '/admin/set-role', '/admin/revoke-user-session', '/admin/revoke-user-sessions'])

export function adminHooks(pool: Pool) {
  return {
    before: createAuthMiddleware(async (ctx) => {
      if (!ctx.path.startsWith('/admin/')) return
      if (!reads.has(ctx.path) && !writes.has(ctx.path)) throw new APIError('FORBIDDEN', { message: 'This administrative action is disabled' })
      const session = await getAuthoritativeSessionFromCtx(ctx)
      if (!session || !(session.user as { role?: string }).role?.split(',').includes('admin'))
        throw new APIError('FORBIDDEN', { message: 'Administrator access required' })
      if (!writes.has(ctx.path)) return
      let target = typeof ctx.body?.userId === 'string' ? ctx.body.userId : null
      if (target === session.user.id && ['/admin/ban-user', '/admin/set-role', '/admin/revoke-user-sessions'].includes(ctx.path))
        throw new APIError('BAD_REQUEST', { message: 'Use another administrator to change your own access' })
      if (ctx.path === '/admin/set-role' && !['admin', 'user'].includes(ctx.body?.role))
        throw new APIError('BAD_REQUEST', { message: 'Invalid role' })
      if (ctx.path === '/admin/revoke-user-session') {
        const result = await pool.query('SELECT "userId" FROM auth_sessions WHERE token=$1', [ctx.body?.sessionToken])
        target = result.rows[0]?.userId ?? null
      }
      const id = randomUUID()
      await pool.query('INSERT INTO auth_admin_audit(id,actor_id,action,target_id,outcome) VALUES($1,$2,$3,$4,$5)',
        [id, session.user.id, ctx.path.slice(7), target, 'pending'])
      ;(ctx.context as typeof ctx.context & { dropletAuditId?: string }).dropletAuditId = id
    }),
    after: createAuthMiddleware(async (ctx) => {
      const id = (ctx.context as typeof ctx.context & { dropletAuditId?: string }).dropletAuditId
      if (id) await pool.query('UPDATE auth_admin_audit SET outcome=$2 WHERE id=$1',
        [id, isAPIError(ctx.context.returned) ? 'rejected' : 'succeeded'])
    }),
  }
}
