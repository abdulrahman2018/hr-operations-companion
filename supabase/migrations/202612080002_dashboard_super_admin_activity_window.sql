-- Super Admin / HR can always read dashboard live signals.
-- Activity older than 14 days is hidden from dashboard queries via a view.

CREATE OR REPLACE FUNCTION public.is_hr_dashboard_viewer()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = public
AS $$
  SELECT COALESCE(
    ((SELECT auth.jwt()) ->> 'role') = 'service_role',
    false
  )
  OR EXISTS (
    SELECT 1
    FROM public.user_roles ur
    JOIN public.roles r ON r.id = ur.role_id
    WHERE ur.user_id = (SELECT auth.uid())
      AND r.code IN ('super_admin', 'hr_admin', 'payroll_admin')
  );
$$;

DROP POLICY IF EXISTS dashboard_signals_deny_writes ON public.dashboard_refresh_signals;
DROP POLICY IF EXISTS dashboard_signals_select_admins ON public.dashboard_refresh_signals;
DROP POLICY IF EXISTS dashboard_signals_service_write ON public.dashboard_refresh_signals;

CREATE POLICY dashboard_signals_select_admins
  ON public.dashboard_refresh_signals
  FOR SELECT
  TO authenticated
  USING ( (SELECT public.is_hr_dashboard_viewer()) );

CREATE POLICY dashboard_signals_service_write
  ON public.dashboard_refresh_signals
  FOR ALL
  TO service_role
  USING (true)
  WITH CHECK (true);

GRANT SELECT ON public.dashboard_refresh_signals TO authenticated;
GRANT ALL ON public.dashboard_refresh_signals TO service_role;

CREATE OR REPLACE VIEW public.dashboard_recent_activities
WITH (security_invoker = true)
AS
SELECT
  id,
  actor_user_id,
  action,
  entity_type,
  entity_id,
  summary,
  metadata,
  created_at,
  GREATEST(0, (CURRENT_DATE - (created_at AT TIME ZONE 'Africa/Cairo')::date))::int AS age_days
FROM public.activity_logs
WHERE created_at >= (now() - interval '14 days');

GRANT SELECT ON public.dashboard_recent_activities TO service_role;
REVOKE ALL ON public.dashboard_recent_activities FROM anon, authenticated;
