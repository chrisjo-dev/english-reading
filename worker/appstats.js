// iOS 앱 익명 사용 통계를 Supabase public.app_days 에 쌓는다(supabase/migrations/0010_app_days.sql).
// 앱(iOS capacitor://localhost, 안드로이드 https://localhost)이 하루 한 줄(설치 번호 iid, 날짜)을 text/plain 으로 보내면 같은 줄을 덮어쓴다.
// 이름, 이메일, IP 는 남기지 않는다. IP 는 횟수 제한(APP_LIMIT)에만 쓴다.
import { REST, VID, DAY, LANG, reply, sbHeaders } from './events.js';

const TABLE = REST + 'app_days';
// 안드로이드 Capacitor 는 https 스킴으로 돈다(기본 androidScheme)
const APPS = new Set(['capacitor://localhost', 'https://localhost']);
const MAX_BODY = 1024;
const KEEP_DAYS = 730; // 보관 2년(2026-12-18 사용자 결정)
const VER = /^\d{1,3}(\.\d{1,3}){1,2}$/;
const READ = /^(en|ja|de)\/20\d\d-\d\d-\d\d$/;
// 셀 수의 상한(0010_app_days.sql 의 check 와 같다)
const COUNTS = { reviewed: 5000, words: 100000, reads: 100000, streak: 10000 };
const int = (v, max) => Number.isInteger(v) && v >= 0 && v <= max;

// 받은 값을 표의 한 줄로 바꾼다. 틀리면 null. 날짜는 기기 날짜라 서버 날짜와 하루 넘게 다르면 버린다
export function row(o, now = new Date()) {
  if (!o || typeof o !== 'object' || typeof o.iid !== 'string' || !VID.test(o.iid)) return null;
  if (typeof o.day !== 'string' || !DAY.test(o.day) || Math.abs(Date.parse(o.day) - now.getTime()) > 2 * 864e5) return null;
  if (typeof o.ver !== 'string' || !VER.test(o.ver)) return null;
  if (o.lang != null && (typeof o.lang !== 'string' || !LANG.test(o.lang))) return null;
  const ids = o.read_ids ?? [];
  if (!Array.isArray(ids) || ids.length > 10 || !ids.every((x) => typeof x === 'string' && READ.test(x))) return null;
  if (typeof o.drilled !== 'boolean' || typeof o.remind !== 'boolean') return null;
  if (!Object.entries(COUNTS).every(([k, max]) => int(o[k], max))) return null;
  return { iid: o.iid, day: o.day, ver: o.ver, lang: o.lang ?? null, read_ids: [...new Set(ids)], drilled: o.drilled,
    remind: o.remind, ...Object.fromEntries(Object.keys(COUNTS).map((k) => [k, o[k]])) };
}

export async function appStats(request, env, fetchImpl = fetch, now = new Date()) {
  if (request.method !== 'POST') return reply(405);
  const APP = request.headers.get('Origin');
  if (!APPS.has(APP)) return reply(403);
  // 앱은 하루 몇 번만 보내므로 사이트 반응(EVENTS_LIMIT 120회)보다 훨씬 낮게 막는다. 출처 머리말은 꾸밀 수 있어 이게 주된 방어다
  if (env.APP_LIMIT) {
    const { success } = await env.APP_LIMIT.limit({ key: request.headers.get('CF-Connecting-IP') || 'none' });
    if (!success) return reply(429, APP);
  }
  if (!env.SUPABASE_SERVICE_ROLE_KEY) return reply(500, APP);
  const text = await request.text();
  if (text.length > MAX_BODY) return reply(400, APP);
  let r;
  try { r = row(JSON.parse(text), now); } catch { r = null; }
  if (!r) return reply(400, APP);
  let res;
  try {
    res = await fetchImpl(TABLE + '?on_conflict=iid,day', { method: 'POST',
      headers: sbHeaders(env.SUPABASE_SERVICE_ROLE_KEY, 'resolution=merge-duplicates,return=minimal'),
      body: JSON.stringify({ ...r, at: now.toISOString().slice(0, 13) + ':00:00Z' }) }); // 받은 시각은 시 단위까지만
  } catch { return reply(502, APP); }
  return reply(res.ok ? 204 : 502, APP);
}

// 보관 기간이 지난 줄을 지운다(하루 한 번 cron)
export async function prune(env, fetchImpl = fetch, now = new Date()) {
  if (!env.SUPABASE_SERVICE_ROLE_KEY) return false;
  const cut = new Date(now.getTime() - KEEP_DAYS * 864e5).toISOString().slice(0, 10);
  const res = await fetchImpl(`${TABLE}?day=lt.${cut}`, { method: 'DELETE', headers: sbHeaders(env.SUPABASE_SERVICE_ROLE_KEY, 'return=minimal') });
  return res.ok;
}
