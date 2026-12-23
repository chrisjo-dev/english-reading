-- 운영 숫자는 2단계 인증(인증 앱)을 거친 토큰(aal2)으로만 읽는다(2026-12-23 사용자 결정 "2단계 인증 붙여").
-- 사이트 다른 페이지의 광고, 분석 스크립트가 로그인 토큰을 읽어 가더라도 그 토큰은 aal1 이라 운영 함수가 거부한다.
-- dkh_is_admin 은 그대로(화면이 "운영자인지"를 보고 2단계 인증 화면을 띄우는 데 쓴다). 거부는 모든 admin_* 의 첫 줄인 dkh_need_admin 에서 한다.
create or replace function public.dkh_need_admin()
returns void language plpgsql stable security definer set search_path = ''
as $$ begin
  if not public.dkh_is_admin() or coalesce(auth.jwt()->>'aal', '') <> 'aal2' then
    raise exception 'not admin' using errcode = '42501';
  end if;
end $$;
revoke all on function public.dkh_need_admin() from public, anon, authenticated;
