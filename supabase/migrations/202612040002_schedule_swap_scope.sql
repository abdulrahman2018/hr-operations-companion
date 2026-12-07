-- Multi-day / full-week schedule exchanges and confirmation metadata.

alter table public.schedule_swap_requests
  drop constraint if exists schedule_swap_requests_type_check;

alter table public.schedule_swap_requests
  add constraint schedule_swap_requests_type_check
  check (request_type in ('swap_days', 'swap_off', 'swap_both'));

alter table public.schedule_swap_requests
  add column if not exists scope text not null default 'single_day';

alter table public.schedule_swap_requests
  add column if not exists day_pairs jsonb not null default '[]'::jsonb;

alter table public.schedule_swap_requests
  add column if not exists confirm_notified_at timestamptz;

alter table public.schedule_swap_requests
  drop constraint if exists schedule_swap_requests_scope_check;

alter table public.schedule_swap_requests
  add constraint schedule_swap_requests_scope_check
  check (scope in ('single_day', 'selected_days', 'full_week'));
