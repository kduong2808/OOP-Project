-- A private MatrixLab workspace per Google-authenticated account.
begin;

create table public.matrixlab_workspaces (
  owner_id uuid primary key references auth.users(id) on delete cascade,
  project jsonb not null,
  revision integer not null default 1 check (revision > 0),
  updated_at timestamptz not null default now(),
  constraint matrixlab_workspace_shape check (
    jsonb_typeof(project) = 'object'
    and project @> '{"schema_version":1}'::jsonb
    and jsonb_typeof(project -> 'matrices') = 'array'
    and jsonb_typeof(project -> 'runs') = 'array'
    and project ?& array['matrices', 'runs']
    and octet_length(project::text) <= 3145728
  )
);

create function public.matrixlab_touch_workspace()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

create trigger matrixlab_workspaces_ts
before update on public.matrixlab_workspaces
for each row execute function public.matrixlab_touch_workspace();

alter table public.matrixlab_workspaces enable row level security;
revoke all on public.matrixlab_workspaces from anon, authenticated;
grant select, insert, update on public.matrixlab_workspaces to authenticated;
create policy "Read owned workspace" on public.matrixlab_workspaces
for select to authenticated using ((select auth.uid()) = owner_id);
create policy "Create owned workspace" on public.matrixlab_workspaces
for insert to authenticated with check ((select auth.uid()) = owner_id);
create policy "Update owned workspace" on public.matrixlab_workspaces
for update to authenticated using ((select auth.uid()) = owner_id)
with check ((select auth.uid()) = owner_id);

commit;
