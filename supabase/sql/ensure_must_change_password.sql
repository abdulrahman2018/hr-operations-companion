-- Idempotent prerequisite for admin-bulk-password-reset.
-- This flag contains no password material. The application must enforce it
-- after authentication and clear it only after the user changes their password.
ALTER TABLE public.profiles
  ADD COLUMN IF NOT EXISTS must_change_password boolean NOT NULL DEFAULT false;

COMMENT ON COLUMN public.profiles.must_change_password IS
  'When true, the signed-in user must change their password before accessing normal application features. Never store passwords here.';
