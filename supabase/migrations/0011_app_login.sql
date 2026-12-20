-- iOS 앱 로그인(1.1, 2026-12-18 사용자 결정: "앱 로그인도 카카오, 구글, 애플로", "단어 기록과 내 해석 노트").
-- 1) Apple 로 가입한 계정도 profiles.provider 에 남긴다.
-- 2) 내 해석 노트(앱 mine:v1)를 사람마다 한 행으로 둔다. drill_state 와 같은 규칙(본인만 읽고 쓰기, user_id 못 바꿈).
-- 3) 탈퇴하면 노트도 지운다(auth.users 의 on delete cascade 로도 지워지지만 drill_state 처럼 함수에 적어 둔다).

-- 1) Apple 가입 ------------------------------------------------------------
alter table public.profiles drop constraint if exists profiles_provider_check;
alter table public.profiles add constraint profiles_provider_check
  check (provider is null or provider in ('kakao', 'google', 'apple'));

create or replace function public.dkh_handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  nick text := nullif(left(btrim(coalesce(
    new.raw_user_meta_data ->> 'nickname',
    new.raw_user_meta_data ->> 'name',
    new.raw_user_meta_data ->> 'full_name', '')), 20), '');
  prov text := new.raw_app_meta_data ->> 'provider';
begin
  -- 메일 주소는 지금처럼 Google 만 옮긴다(Apple 은 가린 주소일 수 있고, 메일 받기는 사이트에서 따로 고른다)
  insert into public.profiles (user_id, nickname, provider, email, mail_verified)
  values (new.id, nick, case when prov in ('kakao', 'google', 'apple') then prov end,
          case when prov = 'google' then new.email end, prov = 'google' and new.email is not null)
  on conflict (user_id) do nothing;
  return new;
end;
$$;
revoke all on function public.dkh_handle_new_user() from public, anon, authenticated;

-- 2) 내 해석 노트 -----------------------------------------------------------
-- data 는 mine:v1 모양({"en/2026-11-24/b": {t, u, m, n, s}}), 크기는 1MB 까지.
create table public.note_state (
  user_id    uuid primary key references auth.users (id) on delete cascade,
  data       jsonb not null default '{}'::jsonb
             check (jsonb_typeof(data) = 'object' and pg_column_size(data) < 1048576),
  updated_at timestamptz not null default now()
);
revoke all on public.note_state from anon, authenticated;
grant select, insert, update on public.note_state to authenticated;
alter table public.note_state enable row level security;

create policy note_select on public.note_state for select to authenticated
  using ((select auth.uid()) = user_id);
create policy note_insert on public.note_state for insert to authenticated
  with check ((select auth.uid()) = user_id);
create policy note_update on public.note_state for update to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

create trigger note_keep_user_id before update on public.note_state
  for each row execute function public.dkh_keep_user_id();

-- 3) 탈퇴 ---------------------------------------------------------------
create or replace function public.delete_my_account()
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
begin
  if uid is null then
    raise exception 'not signed in' using errcode = '42501';
  end if;
  delete from public.events      where user_id = uid;
  delete from public.drill_state where user_id = uid;
  delete from public.note_state  where user_id = uid;
  delete from public.profiles    where user_id = uid;
  delete from auth.users         where id = uid;
  insert into public.events (name) values ('delete_account');
end;
$$;
revoke all on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;

-- 되돌리기(앱 1.1 을 내리기 전에는 하지 않는다):
--   drop table public.note_state;
--   0001 의 delete_my_account, dkh_handle_new_user 와 provider check('kakao', 'google')로 되돌린다
