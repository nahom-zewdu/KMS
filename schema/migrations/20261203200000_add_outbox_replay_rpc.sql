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
  current_company_id text;
  current_delivery_id text;
  current_job_payload jsonb;
BEGIN
  SELECT status, company_id, delivery_id, job_payload
  INTO current_status, current_company_id, current_delivery_id, current_job_payload
  FROM public.ingestion_outbox
  WHERE id = p_outbox_id
  FOR UPDATE;

  IF NOT FOUND OR current_status <> 'dead_letter' THEN
    RETURN false;
  END IF;

  IF current_job_payload->>'company_id' IS DISTINCT FROM current_company_id
     OR current_job_payload->>'record_id' IS DISTINCT FROM current_delivery_id THEN
    RAISE EXCEPTION 'outbox job identity does not match its persisted event'
      USING ERRCODE = '23514';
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
