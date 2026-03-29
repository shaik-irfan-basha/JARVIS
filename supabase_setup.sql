-- 1. Create the commands table for Remote Control
create table public.commands (
  id uuid default gen_random_uuid() primary key,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  command text not null,
  origin text default 'mobile'::text,
  status text default 'pending'::text, -- pending, executing, completed, failed
  response text
);

-- 2. Enable Realtime for this table (Critical for PC to listen)
alter publication supabase_realtime add table public.commands;

-- 3. Row Level Security (RLS)
-- Allow authenticated users (you) to insert commands
alter table public.commands enable row level security;

create policy "Allow authenticated users to insert commands"
on public.commands for insert
to authenticated
with check (true);

create policy "Allow authenticated users to view commands"
on public.commands for select
to authenticated
using (true);

-- Allow the PC (if authenticated or via service role) to update status
create policy "Allow update status"
on public.commands for update
to authenticated
using (true);
