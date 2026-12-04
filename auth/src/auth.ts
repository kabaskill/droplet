import { betterAuth } from 'better-auth'
import { admin, jwt } from 'better-auth/plugins'
import { Pool } from 'pg'
import { adminHooks } from './admin-hooks.ts'
import nodemailer from 'nodemailer'

const baseURL = process.env.BETTER_AUTH_URL ?? 'http://localhost:5173'
const secret = process.env.BETTER_AUTH_SECRET
if (!secret || secret.length < 32) throw new Error('BETTER_AUTH_SECRET must contain at least 32 characters')
const connectionString = process.env.AUTH_DATABASE_URL
if (!connectionString) throw new Error('AUTH_DATABASE_URL is required')

export const pool = new Pool({ connectionString, max: 2, idleTimeoutMillis: 10_000, connectionTimeoutMillis: 5_000 })
pool.on('error', () => console.error('Authentication database connection lost'))
const mail = process.env.SMTP_URL ? nodemailer.createTransport(process.env.SMTP_URL) : null
export const emailEnabled = mail !== null && Boolean(process.env.AUTH_EMAIL_FROM)

async function sendLink(to: string, url: string, subject: string) {
  if (!emailEnabled || !mail) throw new Error('Account email delivery is not configured')
  await mail.sendMail({ from: process.env.AUTH_EMAIL_FROM, to, subject, text: `${subject}\n\n${url}\n\nIf you did not request this, you can ignore this email.` })
}

export const auth = betterAuth({
  appName: 'Droplet',
  baseURL,
  basePath: '/auth',
  secret,
  database: pool,
  trustedOrigins: [new URL(baseURL).origin],
  user: {
    modelName: 'auth_users',
    changeEmail: {
      enabled: emailEnabled,
      sendChangeEmailConfirmation: async ({ user, url }) => sendLink(user.email, url, 'Confirm your Droplet email change'),
    },
  },
  account: { modelName: 'auth_accounts' },
  session: { modelName: 'auth_sessions', expiresIn: 60 * 60 * 24 * 7, updateAge: 60 * 60 * 24 },
  verification: { modelName: 'auth_verifications' },
  emailAndPassword: {
    enabled: true,
    minPasswordLength: 12,
    maxPasswordLength: 128,
    revokeSessionsOnPasswordReset: true,
    sendResetPassword: async ({ user, url }) => sendLink(user.email, url, 'Reset your Droplet password'),
  },
  emailVerification: {
    sendVerificationEmail: async ({ user, url }) => sendLink(user.email, url, 'Verify your Droplet email'),
  },
  hooks: adminHooks(pool),
  rateLimit: { enabled: true, window: 60, max: 60 },
  plugins: [admin(), jwt({
    jwks: { keyPairConfig: { alg: 'EdDSA', crv: 'Ed25519' }, rotationInterval: 60 * 60 * 24 * 30 },
    jwt: {
      issuer: baseURL.replace(/\/$/, '') + '/auth',
      audience: 'droplet-api',
      expirationTime: '5m',
      definePayload: ({ user, session }) => ({ name: user.name, email: user.email, sid: session.id }),
    },
    schema: { jwks: { modelName: 'auth_jwks' } },
  })],
})
