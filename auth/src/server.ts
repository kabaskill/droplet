import { createServer } from 'node:http'
import { fromNodeHeaders, toNodeHandler } from 'better-auth/node'
import { auth, emailEnabled, pool } from './auth.ts'

const handle = toNodeHandler(auth)
const server = createServer(async (request, response) => {
  response.setHeader('Cache-Control', 'no-store')
  if (request.url === '/healthz') {
    response.setHeader('Content-Type', 'application/json')
    response.end(JSON.stringify({ status: 'ok', emailEnabled }))
    return
  }
  if (request.url === '/readyz') {
    try {
      await pool.query('SELECT 1 FROM auth_users LIMIT 1')
      response.end('{"status":"ready"}')
    } catch {
      response.writeHead(503).end('{"status":"unavailable"}')
    }
    return
  }
  if (request.url === '/auth/admin/audit' && request.method === 'GET') {
    try {
      const session = await auth.api.getSession({ headers: fromNodeHeaders(request.headers) })
      if (!session?.user.role?.split(',').includes('admin') || session.user.banned) {
        response.writeHead(403).end('{"error":"Administrator access required"}')
        return
      }
      const result = await pool.query('SELECT id,actor_id,action,target_id,outcome,created_at FROM auth_admin_audit ORDER BY created_at DESC LIMIT 100')
      response.setHeader('Content-Type', 'application/json')
      response.end(JSON.stringify(result.rows))
    } catch { response.writeHead(503).end('{"error":"Audit log unavailable"}') }
    return
  }
  try {
    await handle(request, response)
  } catch {
    console.error('Authentication request failed')
    if (!response.headersSent) response.writeHead(500)
    response.end()
  }
})
server.requestTimeout = 30_000
server.headersTimeout = 15_000
server.listen(Number(process.env.PORT ?? 13000), process.env.HOST ?? '127.0.0.1')

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => server.close(() => void pool.end()))
}
