-- HR profile contact and private-photo persistence
-- Applied to project sazvbqyolopuvhxhvaom.
alter table public.team_leaders
  add column if not exists phone text,
  add column if not exists photo_path text;

comment on column public.employees.phone is 'Employee contact phone number maintained by the HR employee form.';
comment on column public.employees.photo_path is 'Private employee-photos Storage object path, not a public URL.';
comment on column public.team_leaders.phone is 'Team leader contact phone number maintained by the HR employee form.';
comment on column public.team_leaders.photo_path is 'Private employee-photos Storage object path, not a public URL.';
comment on column public.profiles.avatar_path is 'Private employee-photos Storage object path, not a public URL.';

create or replace function public.sync_person_profile_contact_media()
returns trigger language plpgsql security invoker set search_path = public, pg_temp as $$
declare v_profile_id uuid;
begin
  if tg_table_name = 'employees' then
    v_profile_id := new.user_id;
  elsif tg_table_name = 'team_leaders' then
    select la.auth_user_id into v_profile_id
    from public.login_accounts la
    where la.team_leader_id = new.id and la.auth_user_id is not null
    limit 1;
  end if;
  if v_profile_id is not null then
    update public.profiles
       set phone = new.phone, avatar_path = new.photo_path, updated_at = now()
     where id = v_profile_id;
  end if;
  return new;
end;
$$;

drop trigger if exists employees_sync_profile_contact_media on public.employees;
create trigger employees_sync_profile_contact_media
after insert or update of phone, photo_path, user_id on public.employees
for each row execute function public.sync_person_profile_contact_media();

drop trigger if exists team_leaders_sync_profile_contact_media on public.team_leaders;
create trigger team_leaders_sync_profile_contact_media
after insert or update of phone, photo_path on public.team_leaders
for each row execute function public.sync_person_profile_contact_media();

create or replace function public.sync_team_leader_profile_on_login_link()
returns trigger language plpgsql security invoker set search_path = public, pg_temp as $$
declare v_phone text; v_photo_path text;
begin
  if new.team_leader_id is not null and new.auth_user_id is not null then
    select phone, photo_path into v_phone, v_photo_path
    from public.team_leaders where id = new.team_leader_id;
    update public.profiles set phone = v_phone, avatar_path = v_photo_path, updated_at = now()
    where id = new.auth_user_id;
  end if;
  return new;
end;
$$;

drop trigger if exists login_accounts_sync_team_leader_profile on public.login_accounts;
create trigger login_accounts_sync_team_leader_profile
after insert or update of team_leader_id, auth_user_id on public.login_accounts
for each row execute function public.sync_team_leader_profile_on_login_link();

update storage.buckets
set public = false,
    file_size_limit = 5242880,
    allowed_mime_types = array['image/jpeg','image/png','image/webp']
where id = 'employee-photos';

create or replace function public.hr_create_employee(p jsonb)
returns setof public.employees
language plpgsql security definer set search_path=public,pg_temp as $$
declare v_number bigint;
begin
  v_number := nextval(pg_get_serial_sequence('public.employees','employee_number'));
  return query
  insert into public.employees (
    employee_number,employee_code,full_name,email,phone,address,gender,date_of_birth,nationality,
    department_id,team_leader_id,job_title,employment_type,joining_date,basic_salary,status,
    emergency_contact_name,emergency_contact_phone,emergency_contact_relationship,external_bp_id
  ) overriding system value values (
    v_number,'EMP-'||lpad(v_number::text,5,'0'),p->>'full_name',
    nullif(p->>'email',''),nullif(p->>'phone',''),nullif(p->>'address',''),nullif(p->>'gender',''),
    nullif(p->>'date_of_birth','')::date,nullif(p->>'nationality',''),nullif(p->>'department_id','')::uuid,
    (p->>'team_leader_id')::uuid,nullif(p->>'job_title',''),coalesce(nullif(p->>'employment_type',''),'full_time'),
    nullif(p->>'joining_date','')::date,coalesce(nullif(p->>'basic_salary','')::numeric,0),
    coalesce(nullif(p->>'status',''),'active'),nullif(p->>'emergency_contact_name',''),
    nullif(p->>'emergency_contact_phone',''),nullif(p->>'emergency_contact_relationship',''),
    nullif(p->>'external_bp_id','')
  ) returning *;
end;
$$;
revoke all on function public.hr_create_employee(jsonb) from public, anon, authenticated;
grant execute on function public.hr_create_employee(jsonb) to service_role;
