-- Keep at least one administrator in every workspace, even under concurrent role changes.
-- The counter row is updated atomically; a conditional decrement cannot take it below one.

BEGIN;

CREATE TABLE IF NOT EXISTS public.company_admin_counters (
  company_id text PRIMARY KEY REFERENCES public.companies(id) ON DELETE CASCADE,
  admin_count integer NOT NULL CHECK (admin_count >= 0)
);

ALTER TABLE public.company_admin_counters ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.company_admin_counters FROM PUBLIC, anon, authenticated;
GRANT ALL ON TABLE public.company_admin_counters TO service_role;

-- Reconcile the counter from canonical memberships before enabling enforcement.
INSERT INTO public.company_admin_counters (company_id, admin_count)
SELECT c.id, count(cm.user_id) FILTER (WHERE cm.role = 'admin')::integer
FROM public.companies AS c
LEFT JOIN public.company_members AS cm ON cm.company_id = c.id
GROUP BY c.id
ON CONFLICT (company_id) DO UPDATE
SET admin_count = EXCLUDED.admin_count;

DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM public.company_admin_counters WHERE admin_count < 1
  ) THEN
    RAISE EXCEPTION 'cannot enforce workspace admin invariant: at least one company has no administrator';
  END IF;
END $$;

CREATE OR REPLACE FUNCTION public.initialize_company_admin_counter()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
BEGIN
  INSERT INTO public.company_admin_counters (company_id, admin_count)
  VALUES (NEW.id, 0)
  ON CONFLICT (company_id) DO NOTHING;
  RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.sync_company_admin_counter()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
BEGIN
  IF TG_OP = 'INSERT' THEN
    IF NEW.role = 'admin' THEN
      INSERT INTO public.company_admin_counters (company_id, admin_count)
      VALUES (NEW.company_id, 1)
      ON CONFLICT (company_id) DO UPDATE
      SET admin_count = public.company_admin_counters.admin_count + 1;
    END IF;
    RETURN NEW;
  END IF;

  IF TG_OP = 'DELETE' THEN
    IF OLD.role = 'admin' THEN
      UPDATE public.company_admin_counters
      SET admin_count = admin_count - 1
      WHERE company_id = OLD.company_id
        AND admin_count > 1;
      IF NOT FOUND THEN
        RAISE EXCEPTION 'at least one workspace administrator must remain'
          USING ERRCODE = '23514';
      END IF;
    END IF;
    RETURN OLD;
  END IF;

  IF NEW.company_id IS DISTINCT FROM OLD.company_id
     OR NEW.user_id IS DISTINCT FROM OLD.user_id
     OR NEW.is_owner IS DISTINCT FROM OLD.is_owner THEN
    RAISE EXCEPTION 'workspace membership identity and ownership cannot be changed'
      USING ERRCODE = '42501';
  END IF;

  IF OLD.role = 'admin' AND NEW.role <> 'admin' THEN
    UPDATE public.company_admin_counters
    SET admin_count = admin_count - 1
    WHERE company_id = OLD.company_id
      AND admin_count > 1;
    IF NOT FOUND THEN
      RAISE EXCEPTION 'at least one workspace administrator must remain'
        USING ERRCODE = '23514';
    END IF;
  ELSIF OLD.role <> 'admin' AND NEW.role = 'admin' THEN
    UPDATE public.company_admin_counters
    SET admin_count = admin_count + 1
    WHERE company_id = NEW.company_id;
    IF NOT FOUND THEN
      RAISE EXCEPTION 'workspace administrator counter is missing'
        USING ERRCODE = '23503';
    END IF;
  END IF;

  RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.require_company_admin_at_commit()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  current_admin_count integer;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM public.companies WHERE id = NEW.id) THEN
    RETURN NULL;
  END IF;

  SELECT admin_count INTO current_admin_count
  FROM public.company_admin_counters
  WHERE company_id = NEW.id;

  IF current_admin_count IS NULL OR current_admin_count < 1 THEN
    RAISE EXCEPTION 'a workspace must have at least one administrator'
      USING ERRCODE = '23514';
  END IF;
  RETURN NULL;
END;
$$;

REVOKE ALL ON FUNCTION public.initialize_company_admin_counter() FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.sync_company_admin_counter() FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.require_company_admin_at_commit() FROM PUBLIC, anon, authenticated, service_role;

DROP TRIGGER IF EXISTS companies_initialize_admin_counter ON public.companies;
CREATE TRIGGER companies_initialize_admin_counter
AFTER INSERT ON public.companies
FOR EACH ROW EXECUTE FUNCTION public.initialize_company_admin_counter();

DROP TRIGGER IF EXISTS company_members_sync_admin_counter ON public.company_members;
CREATE TRIGGER company_members_sync_admin_counter
AFTER INSERT OR DELETE OR UPDATE OF role, user_id, company_id, is_owner
ON public.company_members
FOR EACH ROW EXECUTE FUNCTION public.sync_company_admin_counter();

DROP TRIGGER IF EXISTS companies_require_admin_at_commit ON public.companies;
CREATE CONSTRAINT TRIGGER companies_require_admin_at_commit
AFTER INSERT ON public.companies
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION public.require_company_admin_at_commit();

COMMIT;
