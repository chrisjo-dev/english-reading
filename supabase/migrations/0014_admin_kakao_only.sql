-- 운영자는 카카오로 가입한 계정만(2026-12-23 사용자 결정 "운영자 로그인은 내 카카오 로그인만 가능해야해").
-- admins 표에 있어도 카카오 계정이 아니면 운영자가 아니다. 운영자 넣기는 0013 과 같이 적용 때 한 번(저장소에 uuid 를 두지 않는다).
create or replace function public.dkh_is_admin()
returns boolean language sql stable security definer set search_path = ''
as $$
  select exists (select 1 from public.admins a join auth.users u on u.id = a.user_id
                  where a.user_id = auth.uid() and u.raw_app_meta_data->>'provider' = 'kakao'
                    and coalesce(u.raw_app_meta_data->'providers', '["kakao"]'::jsonb) = '["kakao"]'::jsonb);
$$;
revoke all on function public.dkh_is_admin() from public, anon;
grant execute on function public.dkh_is_admin() to authenticated;
-- 카카오가 아닌 운영자 줄은 지운다
delete from public.admins a using auth.users u where u.id = a.user_id and u.raw_app_meta_data->>'provider' is distinct from 'kakao';
