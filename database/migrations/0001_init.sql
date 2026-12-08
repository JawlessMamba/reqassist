-- 0001_init.sql — ReqAssist core schema (spec §5.1)
-- Every project-data table carries org_id so RLS can check membership directly.

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------- enums
create type public.member_role as enum ('owner', 'admin', 'member');
create type public.project_status as enum ('draft', 'analyzing', 'ready', 'archived');
create type public.source_kind as enum ('text', 'document', 'audio');
create type public.source_status as enum ('uploaded', 'processing', 'ready', 'failed');
create type public.run_mode as enum ('initial', 'refine');
create type public.run_status as enum ('queued', 'running', 'succeeded', 'failed');
create type public.requirement_type as enum ('functional', 'non_functional', 'constraint', 'business_rule');
create type public.nfr_category as enum (
  'performance', 'security', 'usability', 'reliability', 'availability',
  'scalability', 'maintainability', 'portability', 'compliance'
);
create type public.moscow as enum ('must', 'should', 'could', 'wont');
create type public.review_status as enum ('draft', 'approved', 'rejected');
create type public.issue_kind as enum ('ambiguity', 'missing_info', 'conflict', 'assumption');
create type public.severity as enum ('low', 'medium', 'high');
create type public.issue_status as enum ('open', 'resolved', 'dismissed');
create type public.question_status as enum ('open', 'answered', 'skipped');
create type public.export_format as enum ('pdf', 'docx', 'md', 'csv', 'json');

-- ---------------------------------------------------------------- helpers
create or replace function public.set_updated_at() returns trigger
language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- ---------------------------------------------------------------- accounts
create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  full_name text,
  avatar_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(name) between 1 and 200),
  created_by uuid references auth.users (id) on delete set null,
  plan text not null default 'free' check (plan in ('free')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.organization_members (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organizations (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  role public.member_role not null default 'member',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, user_id)
);
create index organization_members_user_idx on public.organization_members (user_id);

-- ---------------------------------------------------------------- projects
create table public.projects (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organizations (id) on delete cascade,
  created_by uuid references auth.users (id) on delete set null,
  name text not null check (char_length(name) between 1 and 200),
  client_name text check (char_length(client_name) <= 200),
  description text check (char_length(description) <= 2000),
  status public.project_status not null default 'draft',
  confidential boolean not null default true,
  overview jsonb,
  current_run_id uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index projects_org_idx on public.projects (org_id, updated_at desc);

create table public.sources (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organizations (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  kind public.source_kind not null,
  title text not null check (char_length(title) between 1 and 300),
  storage_path text,
  mime_type text,
  size_bytes bigint check (size_bytes >= 0),
  raw_text text,
  char_count integer not null default 0,
  language text check (language in ('english', 'urdu', 'roman_urdu', 'mixed', 'unknown')),
  included boolean not null default true,
  status public.source_status not null default 'uploaded',
  error text,
  audio_seconds numeric,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index sources_project_idx on public.sources (project_id);
create index sources_org_idx on public.sources (org_id);

create table public.analysis_runs (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organizations (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  created_by uuid references auth.users (id) on delete set null,
  version integer not null,
  mode public.run_mode not null default 'initial',
  status public.run_status not null default 'queued',
  stage text,
  provider text,
  models jsonb not null default '[]'::jsonb,
  prompt_versions jsonb not null default '{}'::jsonb,
  tokens_in integer not null default 0,
  tokens_out integer not null default 0,
  llm_calls integer not null default 0,
  latency_ms integer,
  stage_timings jsonb not null default '{}'::jsonb,
  counts jsonb not null default '{}'::jsonb,
  error text,
  error_code text,
  started_at timestamptz,
  finished_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (project_id, version)
);
create index analysis_runs_project_idx on public.analysis_runs (project_id, version desc);
create index analysis_runs_org_idx on public.analysis_runs (org_id);
-- one active run per project (spec §6.1 DoS control)
create unique index analysis_runs_one_active_idx on public.analysis_runs (project_id)
  where status in ('queued', 'running');

alter table public.projects
  add constraint projects_current_run_fk foreign key (current_run_id)
  references public.analysis_runs (id) on delete set null;

-- ---------------------------------------------------------------- spec items
create table public.requirements (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organizations (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  run_id uuid references public.analysis_runs (id) on delete set null,
  code text not null check (code ~ '^(FR|NFR|CON|BR)-[0-9]{3,}$'),
  type public.requirement_type not null,
  nfr_category public.nfr_category,
  title text not null check (char_length(title) <= 300),
  statement text not null check (char_length(statement) <= 4000),
  rationale text,
  priority public.moscow not null default 'should',
  priority_reason text,
  review_status public.review_status not null default 'draft',
  source_refs jsonb not null default '[]'::jsonb,
  inferred boolean not null default false,
  confidence numeric check (confidence is null or (confidence >= 0 and confidence <= 1)),
  acceptance_criteria jsonb not null default '[]'::jsonb, -- NFR criteria live on the requirement
  ai_suggestion text,
  user_edited boolean not null default false,
  manual boolean not null default false,
  deleted_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (project_id, code)
);
create index requirements_project_idx on public.requirements (project_id);
create index requirements_org_idx on public.requirements (org_id);
create index requirements_run_idx on public.requirements (run_id);

create table public.user_stories (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organizations (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  requirement_id uuid references public.requirements (id) on delete cascade,
  run_id uuid references public.analysis_runs (id) on delete set null,
  code text not null check (code ~ '^US-[0-9]{3,}$'),
  role text not null,
  goal text not null,
  benefit text not null,
  priority public.moscow not null default 'should',
  review_status public.review_status not null default 'draft',
  invest_notes text,
  ai_suggestion text,
  user_edited boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (project_id, code)
);
create index user_stories_project_idx on public.user_stories (project_id);
create index user_stories_requirement_idx on public.user_stories (requirement_id);
create index user_stories_org_idx on public.user_stories (org_id);
create index user_stories_run_idx on public.user_stories (run_id);

create table public.acceptance_criteria (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organizations (id) on delete cascade,
  story_id uuid not null references public.user_stories (id) on delete cascade,
  position integer not null check (position >= 0),
  given text not null,
  "when" text not null,
  "then" text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index acceptance_criteria_story_idx on public.acceptance_criteria (story_id, position);
create index acceptance_criteria_org_idx on public.acceptance_criteria (org_id);

create table public.issues (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organizations (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  run_id uuid references public.analysis_runs (id) on delete set null,
  kind public.issue_kind not null,
  severity public.severity not null default 'medium',
  quote text,
  explanation text not null,
  suggestion text,
  requirement_id uuid references public.requirements (id) on delete set null,
  requirement_codes jsonb not null default '[]'::jsonb,
  status public.issue_status not null default 'open',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index issues_project_idx on public.issues (project_id);
create index issues_org_idx on public.issues (org_id);
create index issues_run_idx on public.issues (run_id);
create index issues_requirement_idx on public.issues (requirement_id);

create table public.clarifying_questions (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organizations (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  run_id uuid references public.analysis_runs (id) on delete set null,
  issue_id uuid references public.issues (id) on delete set null,
  question text not null,
  why text,
  priority public.severity not null default 'medium',
  answer text check (char_length(answer) <= 4000),
  answered_at timestamptz,
  status public.question_status not null default 'open',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index clarifying_questions_project_idx on public.clarifying_questions (project_id);
create index clarifying_questions_org_idx on public.clarifying_questions (org_id);
create index clarifying_questions_issue_idx on public.clarifying_questions (issue_id);
create index clarifying_questions_run_idx on public.clarifying_questions (run_id);

create table public.exports (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organizations (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  run_id uuid references public.analysis_runs (id) on delete set null,
  format public.export_format not null,
  storage_path text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index exports_project_idx on public.exports (project_id);
create index exports_org_idx on public.exports (org_id);

-- ---------------------------------------------------------------- usage + audit
create table public.usage_daily (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references public.organizations (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  day date not null,
  analyses integer not null default 0,
  llm_calls integer not null default 0,
  tokens_in integer not null default 0,
  tokens_out integer not null default 0,
  audio_seconds numeric not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (org_id, user_id, day)
);
create index usage_daily_user_idx on public.usage_daily (user_id, day);

create table public.audit_log (
  id uuid primary key default gen_random_uuid(),
  org_id uuid references public.organizations (id) on delete cascade,
  user_id uuid references auth.users (id) on delete set null,
  action text not null,
  entity text,
  entity_id uuid,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index audit_log_org_idx on public.audit_log (org_id, created_at desc);
create index audit_log_user_idx on public.audit_log (user_id);

-- ---------------------------------------------------------------- updated_at triggers
do $$
declare t text;
begin
  foreach t in array array[
    'profiles', 'organizations', 'organization_members', 'projects', 'sources',
    'analysis_runs', 'requirements', 'user_stories', 'acceptance_criteria', 'issues',
    'clarifying_questions', 'exports', 'usage_daily', 'audit_log'
  ] loop
    execute format(
      'create trigger %I before update on public.%I for each row execute function public.set_updated_at()',
      t || '_set_updated_at', t
    );
  end loop;
end;
$$;

-- ---------------------------------------------------------------- sign-up trigger
-- Creates profile, personal organization and owner membership for every new auth user.
create or replace function public.handle_new_user() returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  new_org_id uuid;
  display_name text;
begin
  display_name := coalesce(
    nullif(new.raw_user_meta_data ->> 'full_name', ''),
    nullif(new.raw_user_meta_data ->> 'name', ''),
    split_part(coalesce(new.email, 'user'), '@', 1)
  );

  insert into public.profiles (id, full_name, avatar_url)
  values (new.id, display_name, new.raw_user_meta_data ->> 'avatar_url')
  on conflict (id) do nothing;

  insert into public.organizations (name, created_by)
  values (left(display_name || '''s workspace', 200), new.id)
  returning id into new_org_id;

  insert into public.organization_members (org_id, user_id, role)
  values (new_org_id, new.id, 'owner');

  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();
