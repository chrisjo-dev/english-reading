-- iOS 앱 익명 사용 통계(2026-12-18 사용자 결정 "사용자의 데이터를 받는게 중요해", 계획 dokhaehanip-toss docs/DATA_PLAN.md 1단계).
-- 설치마다 앱이 만든 무작위 번호(iid) 하나에 하루 한 줄. 이름, 이메일, IP, 광고 번호는 남기지 않는다.
-- 쓰는 곳은 api Worker(worker/appstats.js, 서비스 키) 하나뿐이다. 앱과 브라우저(anon, authenticated)는 읽지도 쓰지도 못한다.
-- 2년이 지난 줄은 Worker cron 이 지운다(worker/appstats.js prune).
create table public.app_days (
  iid       text not null check (iid ~ '^[a-f0-9]{32}$'),
  day       date not null,
  at        timestamptz not null default now(),
  ver       text not null check (ver ~ '^\d{1,3}(\.\d{1,3}){1,2}$'),
  lang      text check (lang is null or lang in ('en', 'ja', 'de')),
  read_ids  text[] not null default '{}' check (cardinality(read_ids) <= 10),
  drilled   boolean not null default false,
  reviewed  integer not null default 0 check (reviewed between 0 and 5000),
  words     integer not null default 0 check (words between 0 and 100000),
  reads     integer not null default 0 check (reads between 0 and 100000),
  streak    integer not null default 0 check (streak between 0 and 10000),
  remind    boolean not null default false,
  primary key (iid, day)
);
create index app_days_day_idx on public.app_days (day);

alter table public.app_days enable row level security;
revoke all on public.app_days from anon, authenticated;
grant select, insert, update, delete on public.app_days to service_role;

-- 되돌리기(필요할 때만, Worker 의 /app/stats 를 먼저 끈다): drop table public.app_days;
