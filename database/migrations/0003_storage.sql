-- 0003_storage.sql — private bucket for uploaded sources (spec §2.1)
-- Path layout: {org_id}/{project_id}/{source_id}.{ext}
-- No storage policies are created for authenticated users: only the backend
-- (service role) reads and writes files. Skipped on plain Postgres (tests).

do $$
begin
  if exists (select 1 from information_schema.tables
             where table_schema = 'storage' and table_name = 'buckets') then
    insert into storage.buckets (id, name, public, file_size_limit)
    values ('sources', 'sources', false, 26214400)
    on conflict (id) do update set public = false, file_size_limit = 26214400;
  end if;
end;
$$;
