import { getMigrations } from 'better-auth/db/migration'
import { auth, pool } from './auth.ts'

try {
  const { runMigrations } = await getMigrations(auth.options)
  await runMigrations()
  await pool.query(`
    CREATE TABLE IF NOT EXISTS auth_admin_audit (
      id uuid PRIMARY KEY, actor_id text NOT NULL, action text NOT NULL, target_id text,
      outcome text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX IF NOT EXISTS auth_admin_audit_created ON auth_admin_audit(created_at DESC);
    CREATE OR REPLACE FUNCTION protect_last_auth_admin() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE has_other boolean;
    BEGIN
      IF OLD.role='admin' AND NOT coalesce(OLD.banned,false)
        AND (TG_OP='DELETE' OR NEW.role IS DISTINCT FROM 'admin' OR coalesce(NEW.banned,false)) THEN
        PERFORM pg_advisory_xact_lock(hashtextextended(TG_TABLE_SCHEMA || '.auth-admin',0));
        EXECUTE format('SELECT EXISTS(SELECT FROM %I.auth_users WHERE id<>$1 AND role=''admin'' AND NOT coalesce(banned,false))', TG_TABLE_SCHEMA) INTO has_other USING OLD.id;
        IF NOT has_other THEN
          RAISE EXCEPTION 'Cannot remove the last active administrator';
        END IF;
      END IF;
      IF TG_OP='DELETE' THEN RETURN OLD; END IF;
      RETURN NEW;
    END $$;
    DROP TRIGGER IF EXISTS protect_last_admin ON auth_users;
    CREATE TRIGGER protect_last_admin BEFORE UPDATE OR DELETE ON auth_users
      FOR EACH ROW EXECUTE FUNCTION protect_last_auth_admin();
  `)
  console.log('Droplet authentication schema is current')
} finally {
  await pool.end()
}
