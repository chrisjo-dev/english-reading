// 독해한입 API Worker(api.dokhaehanip.com). 카카오 토큰 교환, 사이트 반응 저장(events.js), 앱 익명 통계 저장(appstats.js), 사이트 감시(watch.js, cron)를 한다. 사이트 자체는 GitHub Pages 가 낸다.
import { kakaoToken, kakaoApp } from './kakao.js';
import { events } from './events.js';
import { mascot } from './mascot.js';
import { appStats, prune } from './appstats.js';
import { appleRevoke } from './apple.js';
import { track, forget, trackPrune } from './track.js';
import { scheduled, CRON_PUBLISHED } from './watch.js';

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    if (pathname === '/kakao/token') return kakaoToken(request, env);
    if (pathname === '/kakao/app') return kakaoApp(request, env);
    if (pathname === '/events') return events(request, env);
    if (pathname === '/mascot') return mascot(request, env);
    if (pathname === '/app/stats') return appStats(request, env);
    if (pathname === '/apple/revoke') return appleRevoke(request, env);
    if (pathname === '/track') return track(request, env);
    if (pathname === '/track/forget') return forget(request, env);
    return new Response('Not Found', { status: 404, headers: { 'Cache-Control': 'no-store' } });
  },
  async scheduled(event, env, ctx) {
    ctx.waitUntil(scheduled(event, env));
    if (event.cron === CRON_PUBLISHED) ctx.waitUntil(trackPrune(env).catch((e) => console.error('dkh_track prune failed', e)));
    if (event.cron === CRON_PUBLISHED) ctx.waitUntil(prune(env).then((ok) => ok || console.error('app_days prune failed'), (e) => console.error('app_days prune failed', e))); // 하루 한 번: 앱 통계 보관 기간 정리. 실패는 로그로 남긴다(처리방침의 2년 삭제 약속)
  },
};
