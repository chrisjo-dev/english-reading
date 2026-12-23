-- 퍼널 분석과 행동 기록(계획 docs/funnel-analytics-plan.md 4, 7, 9, 10, 11절, 2026-12-23 사용자 결정 "이것도 다 구현해").
-- 사람 = 기기(웹 dkh-vid, 앱 iid). 회원은 잇기 표(dkh_identity)로 묶인 기기를 한 사람으로 센다.
-- 쓰는 곳은 api Worker(worker/track.js, 서비스 키)뿐이다. 브라우저(anon, authenticated)는 표를 읽지도 쓰지도 못하고,
-- 운영자(admins)만 admin_* 함수(security definer, 읽기 전용)로 숫자를 본다.
-- 모으지 않는 것: 내 해석 글, AI 질문과 답, 이메일, 이름, IP, 광고 클릭 ID 값, 주소 쿼리.
-- 운영자 넣기(저장소에 넣지 않고 적용 때 한 번): insert into public.admins (user_id) values ('<운영자 uuid>');

-- 1) 표 -----------------------------------------------------------------
create table public.dkh_track (
  id       uuid primary key,                       -- 기기가 만든 번호. 같은 줄을 다시 보내도 한 번만 들어간다
  at       timestamptz not null,                   -- 기기 시각(Worker 가 9절 규칙으로 고친 값)
  recv_at  timestamptz not null default now(),
  device   text not null check (device ~ '^[a-f0-9]{32}$'),
  surface  text not null check (surface in ('web', 'ios', 'android')),
  visit    text check (visit is null or visit ~ '^[a-f0-9]{16}$'),
  user_id  uuid,                                   -- identify 줄에만 Worker 가 토큰으로 채운다
  page     text check (page is null or char_length(page) <= 200),
  name     text not null check (name ~ '^[a-z_]{2,32}$'),
  lang     text check (lang is null or lang in ('en', 'ja', 'de')),
  day      date,
  app_ver  text check (app_ver is null or app_ver ~ '^\d{1,3}(\.\d{1,3}){1,2}$'),
  props    jsonb not null default '{}' check (jsonb_typeof(props) = 'object' and pg_column_size(props) <= 2048),
  flags    text[] not null default '{}' check (flags <@ array['op', 'test', 'bot', 'queued'])
);
create index dkh_track_at_idx on public.dkh_track (at);
create index dkh_track_device_at_idx on public.dkh_track (device, at);
create index dkh_track_name_at_idx on public.dkh_track (name, at);

-- 기기 비밀값의 해시(비회원 지우기 요청 확인용). 처음 보낸 값만 남는다
create table public.dkh_device (
  device text primary key check (device ~ '^[a-f0-9]{32}$'),
  kh     text not null check (kh ~ '^[a-f0-9]{64}$'),
  at     timestamptz not null default now()
);

-- 잇기 표: Worker 가 로그인 토큰을 확인한 뒤 그 토큰의 사용자로만 넣는다
create table public.dkh_identity (
  device  text not null check (device ~ '^[a-f0-9]{32}$'),
  surface text not null check (surface in ('web', 'ios', 'android')),
  user_id uuid not null references auth.users (id) on delete cascade,
  at      timestamptz not null default now(),
  primary key (device, user_id)
);
create index dkh_identity_user_idx on public.dkh_identity (user_id);

-- 바뀐 시점(배포, 앱 출시, 홍보)과 보낸 알림
create table public.dkh_note (
  id   bigint generated always as identity primary key,
  at   timestamptz not null default now(),
  kind text not null check (kind in ('deploy', 'worker', 'app', 'promo', 'alert', 'other')),
  text text not null check (char_length(text) between 1 and 300)
);
create index dkh_note_at_idx on public.dkh_note (at);

create table public.admins (
  user_id uuid primary key references auth.users (id) on delete cascade
);

-- 날마다 요약(보관 기간이 지나도 추이를 보려고). 기록 이름과 화면, 언어마다 줄 수와 기기 수
create table public.dkh_track_daily (
  day     date not null,
  name    text not null,
  surface text not null,
  lang    text not null default '',
  n       integer not null,
  devices integer not null,
  primary key (day, name, surface, lang)
);

alter table public.dkh_track enable row level security;
alter table public.dkh_device enable row level security;
alter table public.dkh_identity enable row level security;
alter table public.dkh_note enable row level security;
alter table public.admins enable row level security;
alter table public.dkh_track_daily enable row level security;
revoke all on public.dkh_track, public.dkh_device, public.dkh_identity, public.dkh_note, public.admins, public.dkh_track_daily
  from anon, authenticated;
grant select, insert, update, delete on public.dkh_track, public.dkh_device, public.dkh_identity, public.dkh_note,
  public.dkh_track_daily to service_role;

-- 2) 공통 도우미 ---------------------------------------------------------
create or replace function public.dkh_is_admin()
returns boolean language sql stable security definer set search_path = ''
as $$ select exists (select 1 from public.admins where user_id = auth.uid()); $$;
revoke all on function public.dkh_is_admin() from public, anon;
grant execute on function public.dkh_is_admin() to authenticated;

create or replace function public.dkh_need_admin()
returns void language plpgsql stable security definer set search_path = ''
as $$ begin
  if not public.dkh_is_admin() then raise exception 'not admin' using errcode = '42501'; end if;
end $$;
revoke all on function public.dkh_need_admin() from public, anon, authenticated;

-- 운영자와 시험, 봇을 뺀 기록. person = 묶인 회원 번호, 없으면 기기 번호
create or replace view public.dkh_ev with (security_invoker = false) as
  select t.id, t.at, t.device, t.surface, t.visit, t.page, t.name, t.lang, t.day, t.app_ver, t.props,
         coalesce(i.user_id::text, t.device) as person, i.user_id is not null as member
    from public.dkh_track t
    left join (select distinct on (device) device, user_id from public.dkh_identity order by device, at) i using (device)
   where not (t.flags && array['op', 'test', 'bot']);
revoke all on public.dkh_ev from public, anon, authenticated;

-- 사람마다의 속성(기간 안 첫 방문의 유입, 캠페인, 기기 종류, 앱 안 브라우저, 첫 지문 수준)
create or replace function public.dkh_people(p_from timestamptz, p_to timestamptz, p_kind text default 'all')
returns table (person text, src text, campaign text, kind text, inapp text, level text, lang text, surface text, app_ver text)
language sql stable security definer set search_path = ''
as $$
  with v as (
    select distinct on (person) person, props->>'src' src, props->'utm'->>'campaign' campaign,
           props->'env'->>'kind' kind, props->'env'->>'inapp' inapp, lang, surface
      from public.dkh_ev where at >= p_from and at < p_to
       and name in (select unnest(case p_kind when 'web' then array['visit'] when 'app' then array['app_first_open', 'app_open']
                                              else array['visit', 'app_first_open', 'app_open'] end))
     order by person, at),
  l as (
    select distinct on (person) person, props->>'level' level, lang
      from public.dkh_ev where name = 'passage_open' and at >= p_from and at < p_to order by person, at),
  a as (
    select distinct on (person) person, app_ver from public.dkh_ev
     where app_ver is not null and at >= p_from and at < p_to order by person, at desc)
  select v.person, coalesce(v.src, case when v.surface = 'web' then 'direct' else 'app' end), v.campaign, v.kind,
         coalesce(v.inapp, 'none'), l.level, coalesce(l.lang, v.lang), v.surface, a.app_ver
    from v left join l using (person) left join a using (person);
$$;
revoke all on function public.dkh_people(timestamptz, timestamptz, text) from public, anon, authenticated;

-- 고르기(p_f): surface(web, ios, android, app), lang, level, src, campaign. 비어 있으면 전체
create or replace function public.dkh_pick(p_from timestamptz, p_to timestamptz, p_f jsonb)
returns table (person text)
language sql stable security definer set search_path = ''
as $$
  select person from public.dkh_people(p_from, p_to, coalesce(p_f->>'_kind', 'all')) p
   where (coalesce(p_f->>'surface', '') = '' or p.surface = p_f->>'surface' or (p_f->>'surface' = 'app' and p.surface <> 'web'))
     and (coalesce(p_f->>'lang', '') = '' or p.lang = p_f->>'lang')
     and (coalesce(p_f->>'level', '') = '' or p.level = p_f->>'level')
     and (coalesce(p_f->>'src', '') = '' or p.src = p_f->>'src')
     and (coalesce(p_f->>'campaign', '') = '' or p.campaign = p_f->>'campaign');
$$;
revoke all on function public.dkh_pick(timestamptz, timestamptz, jsonb) from public, anon, authenticated;

-- 퍼널 단계 번호(계획 3절). 해당 없으면 null
create or replace function public.dkh_step(p_kind text, p_surface text, p_name text, p_props jsonb)
returns int language sql immutable set search_path = ''
as $$
  select case
    when p_kind = 'web' and p_surface = 'web' then case
      when p_name = 'visit' then 1
      when p_name = 'section_view' and p_props->>'section' = 'passage' then 2
      when p_name = 'passage_done' then 3
      when p_name in ('drill_done', 'quiz_done', 'note_write') then 4
      when p_name = 'join_prompt_shown' and p_props->>'from' in ('gate_entry', 'gate_pick', 'gate_result', 'subscribe_card', 'me') then 5
      when p_name = 'join_method' then 6
      when p_name = 'signup' then 7 end
    when p_kind = 'app' and p_surface in ('ios', 'android') then case
      when p_name = 'app_first_open' then 1
      when p_name = 'welcome_choice' then 2
      when p_name = 'passage_open' then 3
      when p_name = 'passage_done' then 4
      when p_name in ('drill_done', 'quiz_done', 'note_write') then 5 end
  end;
$$;

-- 사람마다 각 단계에 처음 닿은 시각. 앞 단계를 한 뒤에 한 것만 센다(2절 순서 규칙)
create or replace function public.dkh_reach(p_kind text, p_from timestamptz, p_to timestamptz, p_f jsonb)
returns table (person text, step int, at timestamptz)
language sql stable security definer set search_path = ''
as $$
  with e as materialized (
    select ev.person, public.dkh_step(p_kind, ev.surface, ev.name, ev.props) s, ev.at
      from public.dkh_ev ev join public.dkh_pick(p_from, p_to, p_f || jsonb_build_object('_kind', p_kind)) using (person)
     where ev.at >= p_from and ev.at < p_to and public.dkh_step(p_kind, ev.surface, ev.name, ev.props) is not null),
  r1 as (select e.person, min(e.at) at from e where s = 1 group by 1),
  r2 as (select e.person, min(e.at) at from e join r1 using (person) where s = 2 and e.at >= r1.at group by 1),
  r3 as (select e.person, min(e.at) at from e join r2 using (person) where s = 3 and e.at >= r2.at group by 1),
  r4 as (select e.person, min(e.at) at from e join r3 using (person) where s = 4 and e.at >= r3.at group by 1),
  r5 as (select e.person, min(e.at) at from e join r4 using (person) where s = 5 and e.at >= r4.at group by 1),
  r6 as (select e.person, min(e.at) at from e join r5 using (person) where s = 6 and e.at >= r5.at group by 1),
  r7 as (select e.person, min(e.at) at from e join r6 using (person) where s = 7 and e.at >= r6.at group by 1)
  select person, 1, at from r1 union all select person, 2, at from r2 union all select person, 3, at from r3
  union all select person, 4, at from r4 union all select person, 5, at from r5
  union all select person, 6, at from r6 union all select person, 7, at from r7;
$$;
revoke all on function public.dkh_reach(text, timestamptz, timestamptz, jsonb) from public, anon, authenticated;

-- 3) 어드민 함수(운영자만, 읽기 전용) --------------------------------------
-- A01, A02: 단계별 사람 수와 앞 단계에서 걸린 시간 중간값(초)
create or replace function public.admin_funnel(p_kind text, p_from timestamptz, p_to timestamptz, p_f jsonb default '{}')
returns table (step int, n bigint, med_sec numeric)
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  return query
    with r as (select * from public.dkh_reach(p_kind, p_from, p_to, p_f))
    select r.step, count(*), round(percentile_cont(0.5) within group (order by extract(epoch from r.at - p.at))::numeric, 0)
      from r left join r p on p.person = r.person and p.step = r.step - 1
     group by r.step order by r.step;
end $$;

-- 나눠 보기: dim = src, campaign, lang, level, kind, inapp, surface, app_ver. 들어옴, 읽음, 마지막 단계(웹 가입, 앱 학습)
create or replace function public.admin_funnel_by(p_kind text, p_dim text, p_from timestamptz, p_to timestamptz, p_f jsonb default '{}')
returns table (val text, entered bigint, read bigint, last bigint)
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  if p_dim not in ('src', 'campaign', 'lang', 'level', 'kind', 'inapp', 'surface', 'app_ver') then
    raise exception 'bad dim' using errcode = '22023';
  end if;
  return query
    with r as (select * from public.dkh_reach(p_kind, p_from, p_to, p_f)),
    p as (select x.person, coalesce(to_jsonb(x)->>p_dim, '(없음)') v from public.dkh_people(p_from, p_to, p_kind) x)
    select p.v, count(*) filter (where r.step = 1),
           count(*) filter (where r.step = case when p_kind = 'web' then 3 else 4 end),
           count(*) filter (where r.step = case when p_kind = 'web' then 7 else 5 end)
      from r join p using (person) group by p.v order by 2 desc limit 50;
end $$;

-- 떠난 사람 보기: p_step 에 닿고 다음 단계에 못 간 사람과 그 사람의 마지막 기록
create or replace function public.admin_dropped(p_kind text, p_step int, p_from timestamptz, p_to timestamptz, p_f jsonb default '{}')
returns table (person text, reached_at timestamptz, last_name text, last_at timestamptz, last_page text)
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  return query
    with r as (select * from public.dkh_reach(p_kind, p_from, p_to, p_f)),
    d as (select a.person, a.at from r a where a.step = p_step
           and not exists (select 1 from r b where b.person = a.person and b.step = p_step + 1))
    select d.person, d.at, l.name, l.at, l.page
      from d cross join lateral (select ev.name, ev.at, ev.page from public.dkh_ev ev
                                  where ev.person = d.person and ev.at >= p_from and ev.at < p_to
                                  order by ev.at desc limit 1) l
     order by d.at desc limit 200;
end $$;

-- A02 곁들이: 알림 켠 비율, 첫 화면 선택별 다음 단계, 알림 켬과 안 켬의 재방문
create or replace function public.admin_app_extra(p_from timestamptz, p_to timestamptz, p_f jsonb default '{}')
returns jsonb
language plpgsql stable security definer set search_path = ''
as $$
declare out jsonb;
begin
  perform public.dkh_need_admin();
  with r as (select * from public.dkh_reach('app', p_from, p_to, p_f)),
  first as (select person, at from r where step = 1),
  ch as (select distinct on (ev.person) ev.person, ev.props->>'choice' choice from public.dkh_ev ev join first using (person)
          where ev.name = 'welcome_choice' and ev.at >= p_from and ev.at < p_to order by ev.person, ev.at),
  rem as (select distinct ev.person from public.dkh_ev ev join first using (person)
           where ev.name = 'remind_on' and ev.at >= p_from and ev.at < p_to),
  back as (select f.person, bool_or(ev.at >= f.at + interval '1 day' and ev.at < f.at + interval '2 day') d1,
                  bool_or(ev.at >= f.at + interval '1 day' and ev.at < f.at + interval '8 day') d7
             from first f join public.dkh_ev ev on ev.person = f.person and ev.name = 'app_open' group by f.person)
  select jsonb_build_object(
    'first', (select count(*) from first),
    'remind_rate', (select round(100.0 * count(*) / nullif((select count(*) from first), 0), 1) from rem),
    'by_choice', (select coalesce(jsonb_agg(jsonb_build_object('choice', c.choice, 'n', c.n, 's3', c.s3, 's4', c.s4, 's5', c.s5, 'd1', c.d1)), '[]')
                    from (select ch.choice, count(distinct ch.person) n,
                                 count(distinct r.person) filter (where r.step = 3) s3,
                                 count(distinct r.person) filter (where r.step = 4) s4,
                                 count(distinct r.person) filter (where r.step = 5) s5,
                                 round(100.0 * count(distinct b.person) filter (where b.d1) / nullif(count(distinct ch.person), 0), 1) d1
                            from ch left join r using (person) left join back b using (person) group by ch.choice) c),
    'remind_back', (select coalesce(jsonb_agg(jsonb_build_object('on', x.on_, 'n', x.n, 'd1', x.d1, 'd7', x.d7)), '[]')
                      from (select (rem.person is not null) on_, count(*) n,
                                   round(100.0 * count(*) filter (where b.d1) / nullif(count(*), 0), 1) d1,
                                   round(100.0 * count(*) filter (where b.d7) / nullif(count(*), 0), 1) d7
                              from first f left join rem using (person) left join back b using (person) group by 1) x)
  ) into out;
  return out;
end $$;

-- A03 지문별
create or replace function public.admin_passages(p_from timestamptz, p_to timestamptz, p_f jsonb default '{}')
returns table (day date, lang text, level text, opened bigint, done_pct numeric, listen_pct numeric, quick_pct numeric,
               quiz_pct numeric, words text, up bigint, down bigint)
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  return query
    with e as (select ev.* from public.dkh_ev ev join public.dkh_pick(p_from, p_to, p_f) using (person)
                where ev.at >= p_from and ev.at < p_to and ev.day is not null),
    k as (select e.day, e.lang, coalesce(e.props->>'level', 'b') level, e.person from e where e.name = 'passage_open'
           group by 1, 2, 3, 4)
    select k.day, k.lang, k.level, count(*),
      round(100.0 * count(*) filter (where exists (select 1 from e where e.person = k.person and e.day = k.day and e.lang = k.lang and e.name = 'passage_done')) / count(*), 0),
      round(100.0 * count(*) filter (where exists (select 1 from e where e.person = k.person and e.day = k.day and e.lang = k.lang and e.name = 'listen_done')) / count(*), 0),
      round(100.0 * count(*) filter (where exists (select 1 from e where e.person = k.person and e.day = k.day and e.lang = k.lang and e.name = 'page_leave'
                                     and (e.props->>'visible_ms')::int < 30000 and coalesce((e.props->>'scroll_max')::int, 0) < 25)) / count(*), 0),
      (select round(100.0 * sum((q.props->>'right')::int) / nullif(sum((q.props->>'total')::int), 0), 0) from e q
        where q.day = k.day and q.lang = k.lang and q.name = 'quiz_done'),
      (select string_agg(w, ', ') from (select w.props->>'word' w from e w where w.day = k.day and w.lang = k.lang and w.name = 'word_audio'
                                          group by 1 order by count(*) desc limit 3) t),
      (select count(*) from e v where v.day = k.day and v.lang = k.lang and v.name = 'topic_vote' and v.props->>'value' = 'up'),
      (select count(*) from e v where v.day = k.day and v.lang = k.lang and v.name = 'topic_vote' and v.props->>'value' = 'down')
      from k group by k.day, k.lang, k.level order by k.day desc, k.lang, k.level limit 120;
end $$;

-- A03 한 지문의 스크롤 깊이 분포(떠난 위치)
create or replace function public.admin_passage_depth(p_lang text, p_day date, p_from timestamptz, p_to timestamptz)
returns table (pct int, n bigint)
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  return query
    select coalesce((ev.props->>'scroll_max')::int, 0), count(distinct ev.person)
      from public.dkh_ev ev where ev.name = 'page_leave' and ev.lang = p_lang and ev.day = p_day and ev.at >= p_from and ev.at < p_to
     group by 1 order by 1;
end $$;

-- A04 가입 안
create or replace function public.admin_join(p_from timestamptz, p_to timestamptz, p_f jsonb default '{}')
returns jsonb
language plpgsql stable security definer set search_path = ''
as $$
declare out jsonb;
begin
  perform public.dkh_need_admin();
  with e as (select ev.* from public.dkh_ev ev join public.dkh_pick(p_from, p_to, p_f) using (person)
              where ev.at >= p_from and ev.at < p_to),
  shown as (select e.props->>'from' src, e.person, min(e.at) at from e where e.name = 'join_prompt_shown' group by 1, 2),
  meth as (select person, min(at) at from e where name = 'join_method' group by 1),
  sign as (select person, min(at) at from e where name = 'signup' group by 1)
  select jsonb_build_object(
    'by_from', (select coalesce(jsonb_agg(x order by x.n desc), '[]') from (
        select s.src "from", count(*) n,
               round(100.0 * count(m.person) filter (where m.at >= s.at) / count(*), 0) start_pct,
               round(100.0 * count(g.person) filter (where g.at >= s.at) / count(*), 0) done_pct
          from shown s left join meth m using (person) left join sign g using (person) group by s.src) x),
    'steps', jsonb_build_array(
        (select count(distinct person) from e where name = 'join_view'),
        (select count(distinct person) from (select person from e where name = 'field_change' and props->>'state' = 'on'
                                              and props->>'field' in ('agree_age', 'agree_priv') group by person having count(distinct props->>'field') = 2) t),
        (select count(distinct person) from e where name = 'join_method'),
        (select count(distinct person) from e where name = 'signup')),
    'methods', (select coalesce(jsonb_agg(x order by x.n desc), '[]') from (
        select m.method, m.n,
               (select count(distinct s.person) from e s where s.name = 'signup' and s.props->>'method' = m.method) done,
               (select count(*) from e f where f.name = 'join_fail' and f.props->>'method' = m.method) fail
          from (select props->>'method' method, count(distinct person) n from e where name = 'join_method' group by 1) m) x),
    'fails', (select coalesce(jsonb_agg(x order by x.n desc), '[]') from (
        select props->>'code' code, count(*) n, max(at) last from e where name = 'join_fail' group by 1) x),
    'consent', jsonb_build_object(
        'ad_yes', (select count(distinct person) from e where name = 'join_marketing' and props->>'consent' = 'yes'),
        'ad_all', (select count(distinct person) from e where name = 'join_marketing'),
        'signup', (select count(distinct person) from sign),
        'mail', (select count(distinct m.person) from e m join sign using (person) where m.name = 'mail_subscribe'),
        'pending', (select count(distinct person) from e where name = 'mail_subscribe' and props->>'state' = 'pending'),
        'wait', (select count(distinct person) from e where name = 'mail_subscribe' and props->>'state' = 'wait'))
  ) into out;
  return out;
end $$;

-- A05 날짜별 핵심 숫자(한국 날짜)
create or replace function public.admin_daily(p_from timestamptz, p_to timestamptz, p_f jsonb default '{}')
returns table (d date, devices bigint, read_pct numeric, signups bigint, app_devices bigint)
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  return query
    with e as (select ev.*, (ev.at at time zone 'Asia/Seoul')::date kd from public.dkh_ev ev
                join public.dkh_pick(p_from, p_to, p_f) using (person) where ev.at >= p_from and ev.at < p_to)
    select kd, count(distinct person) filter (where surface = 'web'),
           round(100.0 * count(distinct person) filter (where name = 'passage_done')
                 / nullif(count(distinct person) filter (where name = 'passage_open'), 0), 0),
           count(distinct person) filter (where name = 'signup'),
           count(distinct person) filter (where surface <> 'web')
      from e group by kd order by kd;
end $$;

-- A05 재방문: 처음 온 날(한국 날짜)을 0일로, 주마다 D1, 7일 안, 30일 안. 창이 다 안 지났으면 null(화면에 "아직")
create or replace function public.admin_cohort(p_app boolean, p_weeks int default 8)
returns table (week date, n bigint, d1 numeric, d7 numeric, d30 numeric)
language plpgsql stable security definer set search_path = ''
as $$
declare today date := (now() at time zone 'Asia/Seoul')::date;
begin
  perform public.dkh_need_admin();
  return query
    with v as (select person, (at at time zone 'Asia/Seoul')::date kd from public.dkh_ev
                where (case when p_app then surface <> 'web' and name in ('app_first_open', 'app_open') else surface = 'web' and name = 'visit' end)
                group by 1, 2),
    f as (select person, min(kd) d0 from v group by 1),
    c as (select f.person, date_trunc('week', f.d0)::date wk, f.d0,
                 bool_or(v.kd = f.d0 + 1) b1, bool_or(v.kd between f.d0 + 1 and f.d0 + 7) b7, bool_or(v.kd between f.d0 + 1 and f.d0 + 30) b30
            from f join v using (person) group by 1, 2, 3)
    select wk, count(*),
           case when max(d0) + 1 < today then round(100.0 * count(*) filter (where b1) / count(*), 0) end,
           case when max(d0) + 7 < today then round(100.0 * count(*) filter (where b7) / count(*), 0) end,
           case when max(d0) + 30 < today then round(100.0 * count(*) filter (where b30) / count(*), 0) end
      from c where wk >= date_trunc('week', today)::date - 7 * (p_weeks - 1) group by wk order by wk;
end $$;

-- A05 앱 버전 분포(기간 안 앱 기기의 마지막 버전)
create or replace function public.admin_versions(p_from timestamptz, p_to timestamptz)
returns table (surface text, app_ver text, n bigint)
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  return query
    select x.surface, x.app_ver, count(*) from (
      select distinct on (device) device, ev.surface, ev.app_ver from public.dkh_ev ev
       where ev.app_ver is not null and ev.at >= p_from and ev.at < p_to order by device, ev.at desc) x
     group by 1, 2 order by 3 desc;
end $$;

-- A06 누른 곳: 순위, 헛누름과 연타, 열 지도 점(최대 3000). page_kind: passage, home, join, me, other / size: phone, tablet, desktop
create or replace function public.admin_clicks(p_from timestamptz, p_to timestamptz, p_page text, p_size text)
returns jsonb
language plpgsql stable security definer set search_path = ''
as $$
declare out jsonb;
begin
  perform public.dkh_need_admin();
  with e as (select ev.* from public.dkh_ev ev where ev.name in ('click', 'dead_click', 'rage_click') and ev.at >= p_from and ev.at < p_to
               and (case when ev.day is not null then 'passage' when ev.page in ('/', '') then 'home'
                         when ev.page like '/join/%' or ev.page like '/login/%' then 'join'
                         when ev.page like '/me/%' then 'me' else 'other' end) = p_page
               and (case when (ev.props->>'vw')::int < 768 then 'phone' when (ev.props->>'vw')::int < 1024 then 'tablet' else 'desktop' end) = p_size)
  select jsonb_build_object(
    'top', (select coalesce(jsonb_agg(x), '[]') from (select props->>'el' el, count(*) n, count(distinct person) people
                                                      from e where name = 'click' group by 1 order by 2 desc limit 20) x),
    'dead', (select coalesce(jsonb_agg(x), '[]') from (select props->>'el' el, name kind, count(*) n, count(distinct person) people
                                                       from e where name <> 'click' group by 1, 2 order by 3 desc limit 20) x),
    'points', (select coalesce(jsonb_agg(jsonb_build_array((props->>'x')::numeric, (props->>'py')::int, name = 'dead_click')), '[]')
                 from (select * from e order by at desc limit 3000) p)
  ) into out;
  return out;
end $$;

-- A07 메일: 캠페인(utm_campaign)마다 들어온 기기와 그중 지문 읽음
create or replace function public.admin_mail(p_from timestamptz, p_to timestamptz)
returns table (campaign text, visits bigint, read bigint, learned bigint)
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  return query
    with v as (select person, props->'utm'->>'campaign' c, min(at) at from public.dkh_ev
                where name = 'visit' and props->>'src' = 'mail' and at >= p_from and at < p_to group by 1, 2)
    select v.c, count(*),
           count(*) filter (where exists (select 1 from public.dkh_ev e where e.person = v.person and e.name = 'passage_done' and e.at >= v.at and e.at < v.at + interval '1 day')),
           count(*) filter (where exists (select 1 from public.dkh_ev e where e.person = v.person and e.name in ('drill_done', 'quiz_done', 'note_write') and e.at >= v.at and e.at < v.at + interval '1 day'))
      from v group by v.c order by v.c desc nulls last limit 120;
end $$;

-- A08 문제 있는 곳: 서명(종류, 메시지, 어디)마다 겪은 기기, 처음 본 때
create or replace function public.admin_problems(p_from timestamptz, p_to timestamptz)
returns table (kind text, msg text, place text, people bigint, n bigint, first_seen timestamptz, is_new boolean)
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  return query
    with e as (select ev.name, ev.person, ev.at,
                      coalesce(ev.props->>'msg', ev.props->>'code', ev.props->>'el', ev.props->>'url', '') m,
                      case ev.name when 'js_error' then concat(ev.props->>'file', ':', ev.props->>'line')
                                   when 'req_fail' then concat(ev.props->>'url', ' ', ev.props->>'status')
                                   when 'media_fail' then ev.props->>'media'
                                   else ev.page end p
                 from public.dkh_ev ev where ev.name in ('js_error', 'req_fail', 'media_fail', 'dead_click', 'rage_click', 'join_fail')),
    s as (select name, m, p, min(at) first_seen from e group by 1, 2, 3)
    select e.name, e.m, e.p, count(distinct e.person), count(*), s.first_seen, s.first_seen >= p_from
      from e join s using (name, m, p) where e.at >= p_from and e.at < p_to
     group by e.name, e.m, e.p, s.first_seen order by (s.first_seen >= p_from) desc, 4 desc limit 100;
end $$;

-- A08 오류 직전 행동: 그 서명을 겪은 기록마다 앞 5줄
create or replace function public.admin_problem_before(p_kind text, p_msg text, p_from timestamptz, p_to timestamptz)
returns table (person text, at timestamptz, seq int, name text, detail text)
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  return query
    with hit as (select ev.person, ev.at from public.dkh_ev ev
                  where ev.name = p_kind and coalesce(ev.props->>'msg', ev.props->>'code', ev.props->>'el', ev.props->>'url', '') = p_msg
                    and ev.at >= p_from and ev.at < p_to order by ev.at desc limit 20)
    select h.person, h.at, b.rn::int, b.name, b.detail from hit h cross join lateral (
      select row_number() over (order by ev.at desc) rn, ev.name,
             coalesce(ev.props->>'el', ev.props->>'from', ev.props->>'mode', ev.page) detail
        from public.dkh_ev ev where ev.person = h.person and ev.at <= h.at and ev.at > h.at - interval '30 minutes'
       order by ev.at desc limit 6) b order by h.at desc, b.rn;
end $$;

-- A09 한 사람의 여정: 기기 번호나 회원 번호. 회원이면 묶인 기기 모두
create or replace function public.admin_journey(p_who text, p_limit int default 500)
returns table (at timestamptz, device text, surface text, name text, page text, lang text, day date, props jsonb)
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  return query
    select ev.at, ev.device, ev.surface, ev.name, ev.page, ev.lang, ev.day, ev.props from public.dkh_ev ev
     where ev.person = p_who or ev.device = p_who
        or ev.person = (select i.user_id::text from public.dkh_identity i where i.device = p_who limit 1)
     order by ev.at desc limit least(p_limit, 2000);
end $$;

-- A10 실시간: 최근 5분 기기 수(화면별), 페이지별, 유입과 캠페인별, 최근 30분 분당
create or replace function public.admin_realtime()
returns jsonb
language plpgsql stable security definer set search_path = ''
as $$
declare out jsonb;
begin
  perform public.dkh_need_admin();
  with e as (select * from public.dkh_ev where at >= now() - interval '30 minutes'),
  n5 as (select * from e where at >= now() - interval '5 minutes'),
  vs as (select distinct on (person) person, props->>'src' src, props->'utm'->>'campaign' c from public.dkh_ev
          where name in ('visit', 'app_open', 'app_first_open') and at >= now() - interval '1 day' order by person, at desc)
  select jsonb_build_object(
    'now', (select count(distinct person) from n5),
    'by_surface', (select coalesce(jsonb_object_agg(surface, n), '{}') from (select surface, count(distinct person) n from n5 group by 1) x),
    'pages', (select coalesce(jsonb_agg(x), '[]') from (select coalesce(page, '(앱 화면)') page, count(distinct person) n from n5 group by 1 order by 2 desc limit 10) x),
    'sources', (select coalesce(jsonb_agg(x), '[]') from (select coalesce(vs.src, 'app') src, vs.c campaign, count(distinct n5.person) n
                                                          from n5 left join vs using (person) group by 1, 2 order by 3 desc limit 10) x),
    'minutes', (select coalesce(jsonb_agg(x order by x.m), '[]') from (select date_trunc('minute', at) m, count(distinct person) n from e group by 1) x)
  ) into out;
  return out;
end $$;

-- A11 바뀐 시점과 알림
create or replace function public.admin_notes(p_from timestamptz, p_to timestamptz)
returns setof public.dkh_note
language plpgsql stable security definer set search_path = ''
as $$ begin
  perform public.dkh_need_admin();
  return query select * from public.dkh_note where at >= p_from and at < p_to order by at desc limit 300;
end $$;

create or replace function public.admin_note_add(p_at timestamptz, p_kind text, p_text text)
returns bigint
language plpgsql volatile security definer set search_path = ''
as $$
declare nid bigint;
begin
  perform public.dkh_need_admin();
  insert into public.dkh_note (at, kind, text) values (coalesce(p_at, now()), p_kind, p_text) returning id into nid;
  return nid;
end $$;

do $$ declare f text; begin
  for f in select p.oid::regprocedure::text from pg_proc p join pg_namespace n on n.oid = p.pronamespace
            where n.nspname = 'public' and p.proname like 'admin\_%' loop
    execute format('revoke all on function %s from public, anon', f);
    execute format('grant execute on function %s to authenticated', f);
  end loop;
end $$;

-- 4) Worker 전용(서비스 키) -----------------------------------------------
-- 시간마다 알림 판정에 쓰는 숫자(계획 11절 알림 1~4). p_hour 는 판정할 한 시간의 시작
create or replace function public.dkh_alert_stats(p_hour timestamptz)
returns jsonb
language sql stable security definer set search_path = ''
as $$
  with h as (select * from public.dkh_ev where at >= p_hour and at < p_hour + interval '1 hour'),
  w as (select * from public.dkh_ev where at >= p_hour - interval '7 days' and at < p_hour - interval '7 days' + interval '1 hour'),
  sig as (select coalesce(props->>'msg', '') || ' @ ' || coalesce(props->>'file', '') || ':' || coalesce(props->>'line', '') s, person, at
            from public.dkh_ev where name = 'js_error' and at >= p_hour - interval '30 days' and at < p_hour + interval '1 hour')
  select jsonb_build_object(
    'rows', (select count(*) from public.dkh_track where recv_at >= p_hour and recv_at < p_hour + interval '1 hour'),
    'rows_week', (select count(*) from public.dkh_track where recv_at >= p_hour - interval '7 days' and recv_at < p_hour - interval '7 days' + interval '1 hour'),
    'people', (select count(distinct person) from h),
    'err_people', (select count(distinct person) from h where name in ('js_error', 'req_fail', 'media_fail')),
    'people_week', (select count(distinct person) from w),
    'err_people_week', (select count(distinct person) from w where name in ('js_error', 'req_fail', 'media_fail')),
    'new_errors', (select coalesce(jsonb_agg(x), '[]') from (
        select s, count(distinct person) n from sig group by s
        having min(at) >= p_hour and count(distinct person) >= 3) x)
  );
$$;
revoke all on function public.dkh_alert_stats(timestamptz) from public, anon, authenticated;
grant execute on function public.dkh_alert_stats(timestamptz) to service_role;

-- 하루 단계 비율(알림 3): 어제까지 7일 평균과 오늘을 견준다. Worker 가 admin_funnel 대신 부른다
create or replace function public.dkh_alert_funnel(p_kind text, p_day date)
returns jsonb
language sql stable security definer set search_path = ''
as $$
  with d as (select g::date d from generate_series(p_day - 7, p_day, interval '1 day') g),
  r as (select d.d, x.step, count(*) n from d cross join lateral public.dkh_reach(p_kind,
          (d.d::timestamp at time zone 'Asia/Seoul'), ((d.d + 1)::timestamp at time zone 'Asia/Seoul'), '{}') x group by 1, 2)
  select coalesce(jsonb_agg(jsonb_build_object('d', d, 'step', step, 'n', n)), '[]') from r;
$$;
revoke all on function public.dkh_alert_funnel(text, date) from public, anon, authenticated;
grant execute on function public.dkh_alert_funnel(text, date) to service_role;

-- 보관 기간 정리와 하루 요약(하루 한 번 Worker cron). 퍼널과 문제 90일, 자세한 기록 30일, 누름 14일(계획 9절)
create or replace function public.dkh_track_prune()
returns void
language plpgsql volatile security definer set search_path = ''
as $$
declare y date := (now() at time zone 'Asia/Seoul')::date - 1;
begin
  insert into public.dkh_track_daily (day, name, surface, lang, n, devices)
    select y, name, surface, coalesce(lang, ''), count(*), count(distinct device) from public.dkh_track
     where at >= (y::timestamp at time zone 'Asia/Seoul') and at < ((y + 1)::timestamp at time zone 'Asia/Seoul')
       and not (flags && array['op', 'test', 'bot'])
     group by 2, 3, 4
  on conflict (day, name, surface, lang) do update set n = excluded.n, devices = excluded.devices;
  delete from public.dkh_track where name in ('click', 'dead_click', 'rage_click') and at < now() - interval '14 days';
  delete from public.dkh_track where name in ('play', 'pause', 'seek', 'rate', 'listen_done', 'view_toggle', 'word_audio', 'copy_passage',
    'ask_copy', 'answer_paste', 'notes_open', 'notes_export', 'openchat_join', 'openchat_close', 'ui_open', 'ui_close', 'scroll',
    'page_leave', 'perf') and at < now() - interval '30 days';
  delete from public.dkh_track where at < now() - interval '90 days';
end $$;
revoke all on function public.dkh_track_prune() from public, anon, authenticated;
grant execute on function public.dkh_track_prune() to service_role;

-- 5) 탈퇴할 때 묶인 기기의 기록도 지운다(0011 의 delete_my_account 에 두 줄 더함) -------
create or replace function public.delete_my_account()
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  devs text[];
begin
  if uid is null then
    raise exception 'not signed in' using errcode = '42501';
  end if;
  -- 이은 기기: 잇기 표와, 혹시 잇기 표에 못 남은 identify 줄의 기기까지
  select coalesce(array_agg(distinct d), '{}') into devs from (
    select device d from public.dkh_identity where user_id = uid
    union select device from public.dkh_track where user_id = uid) x;
  delete from public.dkh_track    where device = any(devs) or user_id = uid;
  delete from public.dkh_device   where device = any(devs);
  delete from public.dkh_identity where user_id = uid;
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

-- 되돌리기(Worker 의 /track 을 먼저 끈다):
--   drop function public.admin_funnel(...) 등 admin_*, dkh_* 함수; drop view public.dkh_ev;
--   drop table public.dkh_track, public.dkh_device, public.dkh_identity, public.dkh_note, public.admins, public.dkh_track_daily;
--   delete_my_account 는 0011 판으로 되돌린다
