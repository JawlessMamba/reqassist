-- 0002_rls.sql — Row Level Security (spec §5.1, §6)
-- A row is visible/writable only to members of its organization.
-- The backend uses the service role (bypasses RLS) and still filters by org_id;
-- these policies are the second wall for any direct client access.

-- Membership helpers. SECURITY DEFINER avoids recursive RLS on organization_members.
create or replace function public.is_org_member(target_org uuid) returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (
    select 1 from public.organization_members m
    where m.org_id = target_org and m.user_id = auth.uid()
  );
$$;

create or replace function public.has_org_role(target_org uuid, roles public.member_role[]) returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (
    select 1 from public.organization_members m
    where m.org_id = target_org and m.user_id = auth.uid() and m.role = any (roles)
  );
$$;

revoke all on function public.is_org_member(uuid) from public;
revoke all on function public.has_org_role(uuid, public.member_role[]) from public;
grant execute on function public.is_org_member(uuid) to authenticated;
grant execute on function public.has_org_role(uuid, public.member_role[]) to authenticated;

-- Enable RLS everywhere.
alter table public.profiles enable row level security;
alter table public.organizations enable row level security;
alter table public.organization_members enable row level security;
alter table public.projects enable row level security;
alter table public.sources enable row level security;
alter table public.analysis_runs enable row level security;
alter table public.requirements enable row level security;
alter table public.user_stories enable row level security;
alter table public.acceptance_criteria enable row level security;
alter table public.issues enable row level security;
alter table public.clarifying_questions enable row level security;
alter table public.exports enable row level security;
alter table public.usage_daily enable row level security;
alter table public.audit_log enable row level security;

-- The anon role never reads app data.
revoke all on all tables in schema public from anon;

-- profiles: a user sees and edits only their own profile.
create policy profiles_select on public.profiles for select to authenticated
  using (id = auth.uid());
create policy profiles_update on public.profiles for update to authenticated
  using (id = auth.uid()) with check (id = auth.uid());

-- organizations: visible to members; editable by owner/admin.
create policy organizations_select on public.organizations for select to authenticated
  using (public.is_org_member(id));
create policy organizations_update on public.organizations for update to authenticated
  using (public.has_org_role(id, array['owner', 'admin']::public.member_role[]))
  with check (public.has_org_role(id, array['owner', 'admin']::public.member_role[]));

-- organization_members: members see the member list of their orgs; owners/admins manage it.
create policy organization_members_select on public.organization_members for select to authenticated
  using (public.is_org_member(org_id));
create policy organization_members_write on public.organization_members for all to authenticated
  using (public.has_org_role(org_id, array['owner', 'admin']::public.member_role[]))
  with check (public.has_org_role(org_id, array['owner', 'admin']::public.member_role[]));

-- projects: members read/create/update; only owner/admin delete.
create policy projects_select on public.projects for select to authenticated
  using (public.is_org_member(org_id));
create policy projects_insert on public.projects for insert to authenticated
  with check (public.is_org_member(org_id));
create policy projects_update on public.projects for update to authenticated
  using (public.is_org_member(org_id)) with check (public.is_org_member(org_id));
create policy projects_delete on public.projects for delete to authenticated
  using (public.has_org_role(org_id, array['owner', 'admin']::public.member_role[]));

-- Project-data tables: full access for org members.
do $$
declare t text;
begin
  foreach t in array array[
    'sources', 'analysis_runs', 'requirements', 'user_stories', 'acceptance_criteria',
    'issues', 'clarifying_questions', 'exports'
  ] loop
    execute format(
      'create policy %I on public.%I for all to authenticated
         using (public.is_org_member(org_id)) with check (public.is_org_member(org_id))',
      t || '_member_all', t
    );
  end loop;
end;
$$;

-- usage_daily: a user reads only their own usage; writes come from the backend.
create policy usage_daily_select on public.usage_daily for select to authenticated
  using (user_id = auth.uid() and public.is_org_member(org_id));

-- audit_log: members can read their org's audit trail; writes come from the backend only.
create policy audit_log_select on public.audit_log for select to authenticated
  using (public.is_org_member(org_id));

grant select, insert, update, delete on all tables in schema public to authenticated;
revoke insert, update, delete on public.usage_daily from authenticated;
revoke insert, update, delete on public.audit_log from authenticated;
