// 퍼널과 행동 기록을 Supabase public.dkh_track 에 쌓는다(계획 docs/funnel-analytics-plan.md 4, 7, 9절, 0013_funnel_track.sql).
// POST /track: 사이트(assets/track.js)와 앱이 묶음({device, surface, rows: [...]})을 text/plain 으로 보낸다.
//   - 4-2 표에 없는 이름은 버리고, 4-1 표에 없는 props 칸은 지운다.
//   - identify 줄은 요청의 Supabase 로그인 토큰을 확인해 그 토큰의 사용자로만 잇기 표에 넣는다. 기기가 보낸 user_id 는 쓰지 않는다.
//   - 한도를 넘으면 누름, 스크롤, 자세한 기록부터 버리고 퍼널 기록(ESSENTIAL)은 끝까지 받는다. 버린 수는 로그에 남긴다.
// POST /track/forget: {device, secret}. 처음 보낸 비밀값 해시와 맞을 때만 그 기기 기록을 지운다(비회원 지우기).
import { REST, VID, DAY, LANG, reply, sbHeaders } from './events.js';

const SITE = 'https://dokhaehanip.com';
const APPS = new Set(['capacitor://localhost', 'https://localhost']);
const AUTH = REST.replace('/rest/v1/', '/auth/v1/user');
const MAX_BODY = 65536;
const MAX_ROWS = 50;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const VISIT = /^[a-f0-9]{16}$/;
const KH = /^[a-f0-9]{64}$/;
const VER = /^\d{1,3}(\.\d{1,3}){1,2}$/;
const BOT = /bot|crawl|spider|slurp|headless|lighthouse|preview|facebookexternalhit|embedly|python-requests|curl|wget/i;

// 4-2 기록 이름
export const NAMES = new Set(('visit page_view page_leave scroll click dead_click rage_click ui_open ui_close section_view points_read '
  + 'passage_open passage_done level_change play pause seek rate listen_done view_toggle word_audio copy_passage drill_start drill_done '
  + 'retry_start retry_done note_compare quiz_done note_write ask_copy answer_paste notes_open notes_export topic_vote lang_request feedback '
  + 'openchat_join openchat_close join_prompt_shown join_view field_change join_method join_step join_marketing join_fail signup login '
  + 'mail_subscribe mail_unsubscribe subscribe_submit identify app_first_open app_open welcome_choice remind_on remind_off offline_open '
  + 'app_badge_click js_error req_fail media_fail perf').split(' '));
// 4-1 props 칸
const PROPS = new Set(('el kind x y px py vw vh sy to_path from_path from section level sent pos seek_from seek_to speed what on word mode '
  + 'scope right total len visible_ms scroll_max pct ui close_by field state method step consent code choice src utm click_id ref_host land '
  + 'first msg file line col stack url status dur_ms media lcp fcp inp cls audio_ready_ms value env n').split(' '));
// 한도를 넘어도 끝까지 받는 기록(퍼널 단계와 A02, A04)
export const ESSENTIAL = new Set(('visit section_view passage_open passage_done drill_done quiz_done note_write join_prompt_shown join_view '
  + 'field_change join_method join_step join_marketing join_fail signup login identify mail_subscribe app_first_open app_open welcome_choice '
  + 'remind_on js_error').split(' '));
const SEARCH = /(^|\.)(google|naver|daum|bing|yahoo|duckduckgo|ecosia|baidu|yandex)\./;
const SOCIAL = /(^|\.)(instagram|facebook|threads|t|x|twitter|kakao|band|youtube|linkedin|reddit|tiktok|pinterest)\.(com|co|net|us|kr)$/;

function clean(v, depth = 0) {
  if (typeof v === 'string') return v.length <= 600 ? v : v.slice(0, 600);
  if (typeof v === 'number') return Number.isFinite(v) ? v : undefined;
  if (typeof v === 'boolean') return v;
  if (v && typeof v === 'object' && !Array.isArray(v) && depth === 0) {
    const o = {};
    for (const [k, x] of Object.entries(v)) {
      if (!/^[a-z_]{1,20}$/.test(k)) continue;
      const c = clean(x, 1);
      if (c !== undefined && typeof c !== 'object') o[k] = c;
    }
    return o;
  }
  return undefined;
}

const INT = new Set('vw vh px py sy visible_ms scroll_max pct right total len line col status dur_ms sent n pos seek_from seek_to audio_ready_ms'.split(' '));
const FRAC = new Set(['x', 'y']);
function typed(k, v) {
  if (INT.has(k)) return Number.isInteger(v) && Math.abs(v) < 2 ** 31 ? v : undefined;
  if (FRAC.has(k)) return typeof v === 'number' && v >= 0 && v <= 1 ? v : undefined;
  return v;
}

// 유입 종류: search, ad, mail, social, direct, app 중 하나(7절)
export function source(props, surface) {
  if (surface !== 'web') return 'app';
  const u = props.utm || {};
  if (u.source === 'mail' || u.medium === 'email') return 'mail';
  if (props.click_id || /^(cpc|paid|ads?|display)$/.test(u.medium || '')) return 'ad';
  if (u.source && /^(instagram|facebook|threads|kakao|band|youtube|x|twitter|linkedin)$/.test(u.source)) return 'social';
  const h = props.ref_host || '';
  if (SEARCH.test(h)) return 'search';
  if (SOCIAL.test(h)) return 'social';
  return 'direct';
}

// 받은 한 줄을 표의 한 줄로 바꾼다. 틀리면 null
export function row(o, base, now) {
  if (!o || typeof o !== 'object' || typeof o.id !== 'string' || !UUID.test(o.id) || !NAMES.has(o.name)) return null;
  let at = typeof o.at === 'number' && Number.isFinite(o.at) ? o.at : now;
  const queued = Array.isArray(o.flags) && o.flags.includes('queued');
  // 기기 시각: 10분 넘게 미래면 받은 시각, 10분 넘게 과거면 나중에 보낸 줄(queued)일 때만 믿는다. 30일보다 오래된 줄은 버린다
  if (at > now + 6e5 || (at < now - 6e5 && !queued)) at = now;
  if (at < now - 30 * 864e5) return null;
  const props = {};
  if (o.props && typeof o.props === 'object') {
    for (const [k, v] of Object.entries(o.props)) {
      if (!PROPS.has(k)) continue;
      const c = typed(k, clean(v));
      if (c !== undefined) props[k] = c;
    }
  }
  if (o.name === 'visit') props.src = source(props, base.surface);
  if (JSON.stringify(props).length > 2000) return null;
  const page = typeof o.page === 'string' && o.page.startsWith('/') ? o.page.split(/[?#]/)[0].slice(0, 200) : null;
  const flags = [...base.flags];
  if (queued) flags.push('queued');
  return {
    id: o.id, at: new Date(at).toISOString(), device: base.device, surface: base.surface,
    visit: typeof o.visit === 'string' && VISIT.test(o.visit) ? o.visit : null, page, name: o.name,
    lang: typeof o.lang === 'string' && LANG.test(o.lang) ? o.lang : null,
    day: typeof o.day === 'string' && DAY.test(o.day) ? o.day : null,
    app_ver: base.app_ver, props, flags,
  };
}

// 묶음 머리(기기, 화면, 앱 판, 표시). 틀리면 null
export function head(b, request, site = SITE) {
  if (!b || typeof b !== 'object' || typeof b.device !== 'string' || !VID.test(b.device)) return null;
  const origin = request.headers.get('Origin');
  // 출처가 화면을 정한다. 앱 출처에서는 기기가 말한 ios, android 만 받는다
  const surface = origin === site ? 'web' : APPS.has(origin) && (b.surface === 'ios' || b.surface === 'android') ? b.surface : null;
  if (!surface) return null;
  const flags = [];
  const f = Array.isArray(b.flags) ? b.flags : [];
  if (f.includes('test') || request.headers.get('x-dkh-test')) flags.push('test');
  if (f.includes('op')) flags.push('op');
  if (f.includes('bot') || BOT.test(request.headers.get('User-Agent') || '')) flags.push('bot');
  const app_ver = surface !== 'web' && typeof b.app_ver === 'string' && VER.test(b.app_ver) ? b.app_ver : null;
  return { device: b.device, surface, app_ver, flags };
}

async function limited(env, ip) {
  for (const [b, key] of [[env.TRACK_LIMIT, ip], [env.TRACK_ALL, 'all']]) {
    if (!b) continue;
    const { success } = await b.limit({ key });
    if (!success) return true;
  }
  return false;
}

// 이 기기의 주인인지: 보낸 비밀값의 해시가 기기에 처음 남은 해시와 같아야 한다(남의 기기 번호만 알아서는 못 잇게).
// 해시가 아직 없으면 이 값을 처음 값으로 남긴다(/track 의 kh 와 같은 규칙)
async function ownsDevice(env, device, sec, fetchImpl) {
  if (typeof sec !== 'string' || !VID.test(sec)) return false;
  const h = await sha256hex(sec);
  try {
    await fetchImpl(REST + 'dkh_device?on_conflict=device', { method: 'POST',
      headers: sbHeaders(env.SUPABASE_SERVICE_ROLE_KEY, 'resolution=ignore-duplicates,return=minimal'), body: JSON.stringify({ device, kh: h }) });
    const r = await fetchImpl(REST + `dkh_device?device=eq.${device}&select=kh`, { headers: sbHeaders(env.SUPABASE_SERVICE_ROLE_KEY) });
    if (!r.ok) return false;
    const rows = await r.json();
    return Array.isArray(rows) && rows.length === 1 && rows[0].kh === h;
  } catch { return false; }
}

// 토큰의 사용자 번호(확인 실패면 null)
export async function tokenUser(env, token, fetchImpl) {
  if (typeof token !== 'string' || token.length < 20 || token.length > 4096) return null;
  try {
    const r = await fetchImpl(AUTH, { headers: { apikey: env.SUPABASE_SERVICE_ROLE_KEY, Authorization: `Bearer ${token}` } });
    if (!r.ok) return null;
    const u = await r.json();
    return typeof u.id === 'string' && UUID.test(u.id) ? u.id : null;
  } catch { return null; }
}

export async function track(request, env, fetchImpl = fetch, nowMs = Date.now()) {
  const origin = request.headers.get('Origin');
  const allowed = origin === (env.SITE_ORIGIN || SITE) || APPS.has(origin);
  if (request.method === 'OPTIONS') return allowed ? new Response(null, { status: 204, headers: {
    'Access-Control-Allow-Origin': origin, 'Access-Control-Allow-Methods': 'POST', 'Access-Control-Allow-Headers': 'Content-Type, x-dkh-test',
    'Access-Control-Max-Age': '86400', Vary: 'Origin' } }) : reply(403);
  if (request.method !== 'POST') return reply(405);
  if (!allowed) return reply(403);
  if (!env.SUPABASE_SERVICE_ROLE_KEY) return reply(500, origin);
  const text = await request.text();
  if (text.length > MAX_BODY) return reply(413, origin);
  let b;
  try { b = JSON.parse(text); } catch { return reply(400, origin); }
  const base = head(b, request, env.SITE_ORIGIN || SITE);
  if (!base || !Array.isArray(b.rows) || b.rows.length === 0 || b.rows.length > MAX_ROWS) return reply(400, origin);
  let rows = b.rows.map((o) => row(o, base, nowMs)).filter(Boolean);
  if (await limited(env, request.headers.get('CF-Connecting-IP') || 'none')) {
    const ip = request.headers.get('CF-Connecting-IP') || 'none';
    const ok = !env.TRACK_LIMIT || (await env.TRACK_LIMIT.limit({ key: 'ess:' + ip })).success;
    const kept = ok ? rows.filter((r) => ESSENTIAL.has(r.name)).slice(0, 5) : [];
    for (const r of kept) for (const k of Object.keys(r.props)) if (typeof r.props[k] === 'string') r.props[k] = r.props[k].slice(0, 120);
    if (kept.length < rows.length) console.log(JSON.stringify({ track_dropped: rows.length - kept.length }));
    rows = kept;
  }
  // identify: 토큰을 확인한 사용자로만 잇는다. 확인이 안 되면 그 줄은 버린다
  if (rows.some((r) => r.name === 'identify')) {
    const uid = await tokenUser(env, b.token, fetchImpl);
    if (uid && await ownsDevice(env, base.device, b.sec, fetchImpl)) {
      const ir = await fetchImpl(REST + 'dkh_identity?on_conflict=device,user_id', { method: 'POST',
        headers: sbHeaders(env.SUPABASE_SERVICE_ROLE_KEY, 'resolution=ignore-duplicates,return=minimal'),
        body: JSON.stringify({ device: base.device, surface: base.surface, user_id: uid }) }).catch(() => null);
      if (ir && ir.ok) { for (const r of rows) if (r.name === 'identify') r.user_id = uid; }
      else rows = rows.filter((r) => r.name !== 'identify');
    } else rows = rows.filter((r) => r.name !== 'identify');
  }
  if (typeof b.kh === 'string' && KH.test(b.kh)) {
    const kr = await fetchImpl(REST + 'dkh_device?on_conflict=device', { method: 'POST',
      headers: sbHeaders(env.SUPABASE_SERVICE_ROLE_KEY, 'resolution=ignore-duplicates,return=minimal'),
      body: JSON.stringify({ device: base.device, kh: b.kh }) }).catch(() => null);
    if (!kr || !kr.ok) return reply(502, origin);
  }
  if (!rows.length) return reply(204, origin);
  let res;
  try {
    res = await fetchImpl(REST + 'dkh_track?on_conflict=id', { method: 'POST',
      headers: sbHeaders(env.SUPABASE_SERVICE_ROLE_KEY, 'resolution=ignore-duplicates,return=minimal'), body: JSON.stringify(rows) });
  } catch { return reply(502, origin); }
  return reply(res.ok ? 204 : 502, origin);
}

export async function sha256hex(s) {
  const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(d)].map((x) => x.toString(16).padStart(2, '0')).join('');
}

export async function forget(request, env, fetchImpl = fetch) {
  const origin = request.headers.get('Origin');
  if (origin !== (env.SITE_ORIGIN || SITE) && !APPS.has(origin)) return reply(403);
  if (request.method !== 'POST') return reply(405);
  if (env.TRACK_LIMIT) {
    const { success } = await env.TRACK_LIMIT.limit({ key: 'forget:' + (request.headers.get('CF-Connecting-IP') || 'none') });
    if (!success) return reply(429, origin);
  }
  if (!env.SUPABASE_SERVICE_ROLE_KEY) return reply(500, origin);
  let b;
  try { b = JSON.parse(await request.text()); } catch { return reply(400, origin); }
  if (!b || typeof b.device !== 'string' || !VID.test(b.device) || typeof b.secret !== 'string' || !VID.test(b.secret)) return reply(400, origin);
  const h = sbHeaders(env.SUPABASE_SERVICE_ROLE_KEY, 'return=minimal');
  try {
    const r = await fetchImpl(`${REST}dkh_device?device=eq.${b.device}&select=kh`, { headers: h });
    const got = r.ok ? await r.json() : [];
    // 기록이 하나도 없던 기기(해시도 없음)는 지울 것이 없다
    if (!got.length) { console.log(JSON.stringify({ forget_no_kh: b.device.slice(0, 8) })); return reply(204, origin); }
    if (got[0].kh !== await sha256hex(b.secret)) return reply(403, origin);
    const d1 = await fetchImpl(`${REST}dkh_track?device=eq.${b.device}`, { method: 'DELETE', headers: h });
    const d2 = await fetchImpl(`${REST}dkh_device?device=eq.${b.device}`, { method: 'DELETE', headers: h });
    return reply(d1.ok && d2.ok ? 204 : 502, origin);
  } catch { return reply(502, origin); }
}

// 보관 기간 정리와 하루 요약(하루 한 번 cron, 0013 의 dkh_track_prune)
export async function trackPrune(env, fetchImpl = fetch) {
  if (!env.SUPABASE_SERVICE_ROLE_KEY) return false;
  const r = await fetchImpl(REST + 'rpc/dkh_track_prune', { method: 'POST', headers: sbHeaders(env.SUPABASE_SERVICE_ROLE_KEY, 'return=minimal'), body: '{}' });
  if (!r.ok) throw new Error('prune ' + r.status);
  return true;
}
