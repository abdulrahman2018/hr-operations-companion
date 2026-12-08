-- Lightweight realtime hints for the Super Admin / HR dashboard.
-- Does not expose HR row data to the browser; only which area changed and when.

CREATE TABLE IF NOT EXISTS public.dashboard_refresh_signals (
  source_table text PRIMARY KEY,
  updated_at timestamptz NOT NULL DEFAULT now(),
  last_action text NOT NULL DEFAULT 'change',
  change_count bigint NOT NULL DEFAULT 1
);

COMMENT ON TABLE public.dashboard_refresh_signals IS
  'Realtime-safe bump signals for the org dashboard. No employee or payroll payload.';

ALTER TABLE public.dashboard_refresh_signals ENABLE ROW LEVEL SECURITY;

CREATE OR REPLACE FUNCTION public.is_hr_dashboard_viewer()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.user_roles ur
    JOIN public.roles r ON r.id = ur.role_id
    WHERE ur.user_id = (SELECT auth.uid())
      AND r.code IN ('super_admin', 'hr_admin', 'payroll_admin')
  );
$$;

DROP POLICY IF EXISTS dashboard_signals_select_admins ON public.dashboard_refresh_signals;
CREATE POLICY dashboard_signals_select_admins
  ON public.dashboard_refresh_signals
  FOR SELECT
  TO authenticated
  USING ( (SELECT public.is_hr_dashboard_viewer()) );

DROP POLICY IF EXISTS dashboard_signals_deny_writes ON public.dashboard_refresh_signals;
CREATE POLICY dashboard_signals_deny_writes
  ON public.dashboard_refresh_signals
  FOR ALL
  TO authenticated, anon
  USING (false)
  WITH CHECK (false);

GRANT SELECT ON public.dashboard_refresh_signals TO authenticated;
GRANT ALL ON public.dashboard_refresh_signals TO service_role;

CREATE OR REPLACE FUNCTION public.bump_dashboard_refresh_signal()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  action_label text := lower(TG_OP);
BEGIN
  INSERT INTO public.dashboard_refresh_signals AS s (source_table, updated_at, last_action, change_count)
  VALUES (TG_TABLE_NAME, now(), action_label, 1)
  ON CONFLICT (source_table) DO UPDATE
    SET updated_at = excluded.updated_at,
        last_action = excluded.last_action,
        change_count = s.change_count + 1;
  RETURN NULL;
END;
$$;

REVOKE ALL ON FUNCTION public.bump_dashboard_refresh_signal() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.bump_dashboard_refresh_signal() TO postgres, service_role;

DO $$
DECLARE
  tbl text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'employees',
    'attendance_records',
    'leave_requests',
    'payroll_records',
    'activity_logs',
    'notifications',
    'weekly_schedules',
    'team_leaders',
    'departments'
  ]
  LOOP
    EXECUTE format('DROP TRIGGER IF EXISTS trg_dashboard_refresh_%I ON public.%I', tbl, tbl);
    EXECUTE format(
      'CREATE TRIGGER trg_dashboard_refresh_%I AFTER INSERT OR UPDATE OR DELETE ON public.%I FOR EACH STATEMENT EXECUTE FUNCTION public.bump_dashboard_refresh_signal()',
      tbl, tbl
    );
  END LOOP;
END $$;

INSERT INTO public.dashboard_refresh_signals (source_table, updated_at, last_action, change_count)
VALUES
  ('employees', now(), 'bootstrap', 0),
  ('attendance_records', now(), 'bootstrap', 0),
  ('leave_requests', now(), 'bootstrap', 0),
  ('payroll_records', now(), 'bootstrap', 0),
  ('activity_logs', now(), 'bootstrap', 0),
  ('notifications', now(), 'bootstrap', 0),
  ('weekly_schedules', now(), 'bootstrap', 0),
  ('team_leaders', now(), 'bootstrap', 0),
  ('departments', now(), 'bootstrap', 0)
ON CONFLICT (source_table) DO NOTHING;

ALTER TABLE public.dashboard_refresh_signals REPLICA IDENTITY FULL;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_publication_tables
    WHERE pubname = 'supabase_realtime'
      AND schemaname = 'public'
      AND tablename = 'dashboard_refresh_signals'
  ) THEN
    ALTER PUBLICATION supabase_realtime ADD TABLE public.dashboard_refresh_signals;
  END IF;
END $$;
