-- Peer day/off swap requests brokered by the team leader.
-- Both agents must agree (requester by creating; peer by accepting) before the weekly schedule changes.

create table if not exists public.schedule_swap_requests (
  id uuid primary key default gen_random_uuid(),
  requester_employee_id uuid not null references public.employees(id) on delete cascade,
  target_employee_id uuid not null references public.employees(id) on delete cascade,
  team_leader_id uuid references public.team_leaders(id) on delete set null,
  request_type text not null default 'swap_days',
  requester_weekday integer not null check (requester_weekday between 0 and 6),
  target_weekday integer not null check (target_weekday between 0 and 6),
  message text not null default '',
  status text not null default 'pending_tl',
  requester_agreed boolean not null default true,
  peer_agreed boolean not null default false,
  tl_forwarded_at timestamptz,
  peer_decided_at timestamptz,
  applied_at timestamptz,
  review_note text,
  created_by_auth_user_id uuid,
  updated_by_auth_user_id uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint schedule_swap_requests_type_check
    check (request_type in ('swap_days', 'swap_off')),
  constraint schedule_swap_requests_status_check
    check (status in ('pending_tl', 'awaiting_peer', 'completed', 'rejected', 'cancelled')),
  constraint schedule_swap_requests_distinct_agents
    check (requester_employee_id <> target_employee_id)
);

create index if not exists ix_schedule_swap_requests_status
  on public.schedule_swap_requests (status, created_at desc);
create index if not exists ix_schedule_swap_requests_requester
  on public.schedule_swap_requests (requester_employee_id);
create index if not exists ix_schedule_swap_requests_target
  on public.schedule_swap_requests (target_employee_id);
create index if not exists ix_schedule_swap_requests_team_leader
  on public.schedule_swap_requests (team_leader_id);

alter table public.schedule_swap_requests enable row level security;
-- Backend service_role only; no anon/authenticated policies.
