-- Explicit, privileged recovery for terminal ingestion outbox rows.
-- A row can be requeued only from dead_letter; repeated requests are no-ops.

BEGIN;

CREATE OR REPLACE FUNCTION public.requeue_ingestion_outbox(p_outbox_id uuid)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  current_status text;
BEGIN
  SELECT status INTO current_status
  FROM public.ingestion_outbox
  WHERE id = p_outbox_id
  FOR UPDATE;

  IF NOT FOUND OR current_status <> 'dead_letter' THEN
    RETURN false;
  END IF;

  UPDATE public.ingestion_outbox
  SET status = 'pending',
      attempt_count = 0,
      available_at = now(),
      locked_by = NULL,
      locked_until = NULL,
      last_error = NULL,
      published_at = NULL,
      updated_at = now()
  WHERE id = p_outbox_id
    AND status = 'dead_letter';

  RETURN FOUND;
END;
$$;

REVOKE ALL ON FUNCTION public.requeue_ingestion_outbox(uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.requeue_ingestion_outbox(uuid) TO service_role;

COMMIT;
