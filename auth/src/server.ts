import { createServer } from 'node:http'
import { toNodeHandler } from 'better-auth/node'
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
