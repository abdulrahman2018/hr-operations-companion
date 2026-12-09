-- Support contacts live in company_settings as JSON values (setting_key / setting_value).
-- Extend notification preferences and add an email outbox for payslips / weekly schedules.

ALTER TABLE public.notification_preferences
  ADD COLUMN IF NOT EXISTS schedule_alerts boolean NOT NULL DEFAULT true,
  ADD COLUMN IF NOT EXISTS email_enabled boolean NOT NULL DEFAULT false,
  ADD COLUMN IF NOT EXISTS email_payslip boolean NOT NULL DEFAULT true,
  ADD COLUMN IF NOT EXISTS email_schedule boolean NOT NULL DEFAULT true;

CREATE TABLE IF NOT EXISTS public.email_outbox (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kind text NOT NULL,
  to_email text NOT NULL,
  subject text NOT NULL,
  body_text text NOT NULL DEFAULT '',
  body_html text NOT NULL DEFAULT '',
  status text NOT NULL DEFAULT 'pending',
  error_message text,
  related_entity_type text,
  related_entity_id text,
  requested_by uuid,
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  sent_at timestamptz
);

CREATE INDEX IF NOT EXISTS email_outbox_status_created_idx
  ON public.email_outbox (status, created_at DESC);

ALTER TABLE public.email_outbox ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS email_outbox_deny_clients ON public.email_outbox;
CREATE POLICY email_outbox_deny_clients
  ON public.email_outbox
  FOR ALL
  TO anon, authenticated
  USING (false)
  WITH CHECK (false);

GRANT ALL ON public.email_outbox TO service_role;

INSERT INTO public.company_settings (setting_key, setting_value, description)
VALUES
  ('hr_email', '"hr@company.local"'::jsonb, 'HR contact email shown in Help'),
  ('hr_phone', '""'::jsonb, 'HR contact phone shown in Help'),
  ('it_email', '"it@company.local"'::jsonb, 'IT contact email shown in Help'),
  ('it_phone', '""'::jsonb, 'IT contact phone shown in Help'),
  ('support_hours', '"Sunday–Thursday, 10:00–18:00 Cairo time"'::jsonb, 'Support hours shown in Help')
ON CONFLICT (setting_key) DO NOTHING;
