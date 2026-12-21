-- 광고성 정보 수신 동의(선택)를 서버에 남긴다(2026-12-21 사용자 결정: 가입 때 묻고, 기존 회원은 로그인 때 한 번 묻기, 수단은 이메일과 앱 알림,
-- 시안 앱 T53~T55, 웹 K34~K36). 정보통신망법 제50조: 동의는 선택, 동의와 철회 시각을 남기고 처리 결과(보낸 쪽, 날짜, 결과)를 알린다.
-- marketing_at: 지금 동의한 시각(철회하면 비움). marketing_asked_at: 마지막으로 물은 시각(기존 회원에게 한 번만 묻기).
-- marketing_consent_log: 동의와 철회 기록(입증용). 어느 문구(text_version)에, 어느 화면(via)에서 했는지도 남긴다. 클라이언트는 칸을 직접 쓰지 못하고 set_marketing() 으로만 바꾼다.

alter table public.profiles add column marketing_at timestamptz;
alter table public.profiles add column marketing_asked_at timestamptz;

create table public.marketing_consent_log (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  agreed boolean not null,
  source text not null check (source in ('app', 'web')),
  via text not null check (via in ('signup', 'ask', 'settings')),  -- 가입 화면, 기존 회원 한 번 묻기, 계정 화면이나 마이페이지
  text_version text not null,  -- 동의 문구 판. 문구를 바꾸면 앱과 웹의 판 이름도 바꾼다(m1: 2026-12-21 "광고성 정보를 받을게요, 이메일, 앱 알림")
  at timestamptz not null default now()
);
alter table public.marketing_consent_log enable row level security;
revoke all on public.marketing_consent_log from anon, authenticated;

-- agree: true 동의, false 철회(또는 "받지 않을게요"). 처리 시각을 돌려준다(화면의 처리 결과 안내에 쓴다)
create or replace function public.set_marketing(agree boolean, src text, via text, text_version text)
returns timestamptz
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  t timestamptz := now();
begin
  if uid is null then
    raise exception 'not signed in' using errcode = '42501';
  end if;
  if src not in ('app', 'web') or via not in ('signup', 'ask', 'settings') or coalesce(text_version, '') = '' then
    raise exception 'bad source' using errcode = '22023';
  end if;
  update public.profiles
     set marketing_at = case when agree then t end, marketing_asked_at = t
   where user_id = uid;
  insert into public.marketing_consent_log (user_id, agreed, source, via, text_version, at) values (uid, agree, src, via, text_version, t);
  return t;
end;
$$;
revoke all on function public.set_marketing(boolean, text, text, text) from public, anon;
grant execute on function public.set_marketing(boolean, text, text, text) to authenticated;

-- 되돌리기(필요할 때만, 앱과 웹 코드를 먼저 되돌린다):
--   drop function public.set_marketing(boolean, text, text, text);
--   drop table public.marketing_consent_log;
--   alter table public.profiles drop column marketing_asked_at, drop column marketing_at;
