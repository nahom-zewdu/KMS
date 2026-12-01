-- Enforce a single company owner for each GitHub App installation.
-- Tenant resolution uses installation_id as the strongest GitHub identity;
-- ambiguous mappings must fail at the database boundary, not depend on row order.
-- Existing duplicate mappings are intentionally not auto-reconciled.

BEGIN;

DO $$
BEGIN
  IF EXISTS (
    SELECT 1
    FROM public.company_integrations
    WHERE provider='github'
      AND installation_id IS NOT NULL
    GROUP BY installation_id
    HAVING count(*) > 1
  ) THEN
    RAISE EXCEPTION 'duplicate GitHub installation_id mappings exist; reconcile company ownership before applying';
  END IF;
END $$;

CREATE UNIQUE INDEX IF NOT EXISTS company_integrations_github_installation_id_key
  ON public.company_integrations (installation_id)
  WHERE provider='github' AND installation_id IS NOT NULL;

COMMIT;
