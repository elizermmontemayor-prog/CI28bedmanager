-- Run this in Supabase SQL Editor for project vaothceczaxjrynfdlvz.
-- This creates the shared reservation table used by the CI Bed Manager app.

create table if not exists public.reservations (
  id text primary key,
  name text not null,
  contact text,
  start_date date not null,
  end_date date not null,
  duration integer not null check (duration > 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create or replace function public.set_reservations_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists reservations_updated_at on public.reservations;
create trigger reservations_updated_at
before update on public.reservations
for each row
execute function public.set_reservations_updated_at();

alter table public.reservations enable row level security;

-- Patient pages need read access.
drop policy if exists "Reservations are readable by everyone" on public.reservations;
create policy "Reservations are readable by everyone"
on public.reservations
for select
to anon
using (true);

-- The current static app writes from the browser after the Doctor passcode screen.
-- This makes the app functional, but it is not strong security because anon keys are public.
-- For production-grade doctor-only writes, use Supabase Auth or an Edge Function.
drop policy if exists "Browser app can insert reservations" on public.reservations;
create policy "Browser app can insert reservations"
on public.reservations
for insert
to anon
with check (true);

drop policy if exists "Browser app can update reservations" on public.reservations;
create policy "Browser app can update reservations"
on public.reservations
for update
to anon
using (true)
with check (true);

drop policy if exists "Browser app can delete reservations" on public.reservations;
create policy "Browser app can delete reservations"
on public.reservations
for delete
to anon
using (true);

-- Enable realtime publication for reservation changes.
do $$
begin
  if not exists (
    select 1
    from pg_publication_tables
    where pubname = 'supabase_realtime'
      and schemaname = 'public'
      and tablename = 'reservations'
  ) then
    alter publication supabase_realtime add table public.reservations;
  end if;
end;
$$;
