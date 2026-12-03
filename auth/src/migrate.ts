import { getMigrations } from 'better-auth/db/migration'
import { auth, pool } from './auth.ts'

try {
  const { runMigrations } = await getMigrations(auth.options)
  await runMigrations()
  console.log('Droplet authentication schema is current')
} finally {
  await pool.end()
}
