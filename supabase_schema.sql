-- Run this once in Supabase Dashboard > SQL Editor.
create table if not exists public.linkedin_tokens (
  id integer primary key check (id = 1),
  token text not null,
  expires_at bigint not null
);

-- The table is accessed only by the server using its service-role key.
alter table public.linkedin_tokens enable row level security;
revoke all on table public.linkedin_tokens from anon, authenticated;
