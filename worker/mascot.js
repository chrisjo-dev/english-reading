// 회원별 마스코트 커스텀 설정을 Supabase public.mascot_prefs 에 읽고 쓴다(표 만들기는 docs/MASCOT_API.md 의 SQL).
// GET /mascot 은 저장한 설정을, PUT /mascot 은 {"prefs": {...}} 를 덮어쓴다. 사이트와 앱(capacitor://localhost) 출처만 받고, IP 마다 EVENTS_LIMIT 번까지만 받는다.
// 회원은 Authorization: Bearer <Supabase 로그인 토큰> 을 Supabase Auth 에 물어 확인한다. 회원 번호는 그 답의 id 만 쓴다.
// 비밀값: npx wrangler secret put SUPABASE_SERVICE_ROLE_KEY. 브라우저에는 이 표의 권한이 없다.
import { REST, reply, sbHeaders } from './events.js';

const AUTH_USER = 'https://kfprgssvigujxphfmlth.supabase.co/auth/v1/user';
const SITE = 'https://dokhaehanip.com';
const APP = 'capacitor://localhost';
const MAX_BODY = 1024;
const MAX_FIELDS = 8;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const KEY = /^[a-z]{1,12}$/;
const VALUE = /^[a-z0-9_-]{1,24}$/;

function json(status, body, origin) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Cache-Control': 'no-store', 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': origin, Vary: 'Origin' },
  });
}

// 받은 본문에서 prefs 를 꺼낸다. 틀리면 null
export function parsePrefs(text) {
  let o;
  try { o = JSON.parse(text); } catch { return null; }
  if (!o || typeof o !== 'object' || Array.isArray(o)) return null;
  const p = o.prefs;
  if (!p || typeof p !== 'object' || Array.isArray(p)) return null;
  const keys = Object.keys(p);
  if (keys.length > MAX_FIELDS) return null;
  for (const k of keys) {
    if (!KEY.test(k) || typeof p[k] !== 'string' || !VALUE.test(p[k])) return null;
  }
  return p;
}

export async function mascot(request, env, fetchImpl = fetch) {
  const origin = request.headers.get('Origin');
  const allowed = [env.SITE_ORIGIN || SITE, APP];
  if (!allowed.includes(origin)) return reply(403);
  if (request.method === 'OPTIONS') {
    return new Response(null, {
      status: 204,
      headers: {
        'Cache-Control': 'no-store',
        'Access-Control-Allow-Origin': origin,
        'Access-Control-Allow-Methods': 'GET, PUT, OPTIONS',
        'Access-Control-Allow-Headers': 'Authorization, Content-Type',
        Vary: 'Origin',
      },
    });
  }
  if (request.method !== 'GET' && request.method !== 'PUT') return reply(405, origin);
  if (env.EVENTS_LIMIT) {
    const ip = request.headers.get('CF-Connecting-IP') || 'none';
    const { success } = await env.EVENTS_LIMIT.limit({ key: ip });
    if (!success) return reply(429, origin);
  }
  const key = env.SUPABASE_SERVICE_ROLE_KEY;
  if (!key) return reply(500, origin);

  const m = /^Bearer (\S+)$/.exec(request.headers.get('Authorization') || '');
  if (!m) return reply(401, origin);
  let id;
  try {
    const res = await fetchImpl(AUTH_USER, { method: 'GET', headers: { apikey: key, Authorization: `Bearer ${m[1]}` } });
    if (res.status !== 200) return reply(401, origin);
    const u = await res.json();
    id = u && typeof u.id === 'string' && UUID.test(u.id) ? u.id : null;
  } catch { return reply(502, origin); }
  if (!id) return reply(401, origin);

  if (request.method === 'GET') {
    try {
      const res = await fetchImpl(REST + `mascot_prefs?user_id=eq.${id}&select=prefs`, { method: 'GET', headers: sbHeaders(key, 'return=representation') });
      if (!res.ok) return reply(502, origin);
      const rows = await res.json();
      const prefs = Array.isArray(rows) && rows[0] && rows[0].prefs && typeof rows[0].prefs === 'object' ? rows[0].prefs : {};
      return json(200, { prefs }, origin);
    } catch { return reply(502, origin); }
  }

  const text = await request.text();
  if (text.length > MAX_BODY) return reply(400, origin);
  const prefs = parsePrefs(text);
  if (!prefs) return reply(400, origin);
  // 같은 회원이 다시 저장하면 설정과 시각을 덮어쓴다
  try {
    const res = await fetchImpl(REST + 'mascot_prefs?on_conflict=user_id', {
      method: 'POST',
      headers: sbHeaders(key, 'resolution=merge-duplicates,return=minimal'),
      body: JSON.stringify({ user_id: id, prefs, at: new Date().toISOString() }),
    });
    return reply(res.ok ? 204 : 502, origin);
  } catch { return reply(502, origin); }
}
