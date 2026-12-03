-- FLIXORA : comptes (chaque compte retrouve ses profils, sa progression et Ma liste sur tous ses appareils)
create table if not exists public.flixora_comptes (
  user_id uuid primary key references auth.users (id) on delete cascade,
  donnees jsonb not null default '{}'::jsonb,
  maj timestamptz not null default now()
);
alter table public.flixora_comptes enable row level security;

create policy "lire son compte" on public.flixora_comptes
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "creer son compte" on public.flixora_comptes
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "modifier son compte" on public.flixora_comptes
  for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
