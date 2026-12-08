-- Task-centered Ramp work sessions.
-- Sessions are company-scoped and owned by the engineer who created them.

BEGIN;

CREATE TABLE IF NOT EXISTS public.ramp_work_sessions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  company_id TEXT NOT NULL,
  created_by TEXT NOT NULL,
  task JSONB NOT NULL CHECK (jsonb_typeof(task) = 'object'),
  state TEXT NOT NULL DEFAULT 'understand_task' CHECK (
    state IN (
      'understand_task',
      'map_system',
      'trace_behavior',
      'inspect_verification',
      'resolve_unknowns',
      'ready_to_attempt'
    )
  ),
  readiness TEXT NOT NULL DEFAULT 'needs_context' CHECK (
    readiness IN ('blocked', 'needs_context', 'ready_for_review', 'engineer_confirmed')
  ),
  investigation JSONB NOT NULL DEFAULT
    '{"system_context":[],"behavior_to_trace":[],"verification":[],"unknowns":[]}'::jsonb
    CHECK (jsonb_typeof(investigation) = 'object'),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ramp_work_sessions_company_id_id_key UNIQUE (company_id, id)
);

CREATE INDEX IF NOT EXISTS idx_ramp_work_sessions_company_creator_updated
  ON public.ramp_work_sessions (company_id, created_by, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_ramp_work_sessions_task_repository
  ON public.ramp_work_sessions ((task ->> 'repository'));

ALTER TABLE public.ramp_work_sessions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.ramp_work_sessions FROM anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON TABLE public.ramp_work_sessions TO authenticated;
GRANT ALL ON TABLE public.ramp_work_sessions TO service_role;

CREATE POLICY "members read own Ramp work sessions"
ON public.ramp_work_sessions
FOR SELECT TO authenticated
USING (
  created_by = auth.uid()::text
  AND public.is_company_member(company_id)
);

CREATE POLICY "members create own Ramp work sessions"
ON public.ramp_work_sessions
FOR INSERT TO authenticated
WITH CHECK (
  public.assert_real_company(company_id)
  AND created_by = auth.uid()::text
  AND public.is_company_member(company_id)
);

CREATE POLICY "members update own Ramp work sessions"
ON public.ramp_work_sessions
FOR UPDATE TO authenticated
USING (
  created_by = auth.uid()::text
  AND public.is_company_member(company_id)
)
WITH CHECK (
  created_by = auth.uid()::text
  AND public.assert_real_company(company_id)
  AND public.is_company_member(company_id)
);

COMMIT;
