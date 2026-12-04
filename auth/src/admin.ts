import { randomUUID } from 'node:crypto'
import { pool } from './auth.ts'

const email = process.argv[2]?.trim()
if (!email) throw new Error('Usage: node src/admin.ts <existing-account-email>')
const connection = await pool.connect()
try {
  await connection.query('BEGIN')
  const { rows } = await connection.query('UPDATE auth_users SET role=$1 WHERE lower(email)=lower($2) RETURNING id', ['admin', email])
  if (rows.length !== 1) throw new Error('Create this account before granting administrator access')
  await connection.query('INSERT INTO auth_admin_audit(id,actor_id,action,target_id,outcome) VALUES($1,$2,$3,$2,$4)', [randomUUID(),rows[0].id,'bootstrap-admin','succeeded'])
  await connection.query('COMMIT')
  console.log('Administrator access granted')
} catch (error) {
  await connection.query('ROLLBACK')
  throw error
} finally {
  connection.release()
  await pool.end()
}
