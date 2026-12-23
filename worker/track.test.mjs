// node --test worker/  (의존 없음)
import test from 'node:test';
import assert from 'node:assert/strict';
import { track, forget, row, head, source, sha256hex, NAMES, ESSENTIAL } from './track.js';

const SITE = 'https://dokhaehanip.com';
const NOW = Date.parse('2026-12-23T03:00:00Z');
const env = { SUPABASE_SERVICE_ROLE_KEY: 'sb_secret_x' };
const DEV = 'a'.repeat(32);
let n = 0;
const id = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const ev = (name, props = {}, extra = {}) => ({ id: id(), at: NOW - 1000, name, visit: 'b'.repeat(16), page: '/en/2026-12-23/?x=1', lang: 'en', day: '2026-12-23', props, ...extra });
const req = (body, origin = SITE, headers = {}) => new Request('https://api.dokhaehanip.com/track', {
  method: 'POST', headers: { Origin: origin, 'Content-Type': 'text/plain', 'CF-Connecting-IP': '1.2.3.4', ...headers }, body: JSON.stringify(body),
});
const recorder = (answers = {}) => {
  const calls = [];
  const f = async (url, init = {}) => {
    calls.push({ url, init });
    for (const [k, v] of Object.entries(answers)) if (url.includes(k)) return await v();
    return new Response(null, { status: 201 });
  };
  return { calls, f };
};

test('허용한 이름만 받고 모르는 props 칸과 주소 쿼리는 지운다', async () => {
  const { calls, f } = recorder();
  const body = { device: DEV, surface: 'web', rows: [ev('click', { el: 'passage.play', x: 0.5, secret: 'no', note: 'hi' }), ev('evil_name')] };
  const r = await track(req(body), env, f, NOW);
  assert.equal(r.status, 204);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), SITE);
  const sent = JSON.parse(calls.at(-1).init.body);
  assert.equal(sent.length, 1);
  assert.deepEqual(sent[0].props, { el: 'passage.play', x: 0.5 });
  assert.equal(sent[0].page, '/en/2026-12-23/');
  assert.equal(sent[0].surface, 'web');
  assert.match(calls.at(-1).url, /dkh_track\?on_conflict=id$/);
  assert.match(calls.at(-1).init.headers.Prefer, /ignore-duplicates/, '같은 id 를 다시 보내도 한 번만');
});

test('출처 셋만 받고, 화면은 출처가 정한다', async () => {
  const no = async () => { throw new Error('should not call'); };
  const body = { device: DEV, surface: 'ios', rows: [ev('visit')] };
  assert.equal((await track(req(body, 'https://evil.example'), env, no, NOW)).status, 403);
  assert.equal((await track(req(body, null), env, no, NOW)).status, 403);
  const { calls, f } = recorder();
  await track(req(body, SITE), env, f, NOW);
  assert.equal(JSON.parse(calls.at(-1).init.body)[0].surface, 'web', '사이트 출처에서 ios 라고 해도 web');
  for (const o of ['capacitor://localhost', 'https://localhost']) {
    const c = recorder();
    assert.equal((await track(req({ ...body, app_ver: '1.3' }, o), env, c.f, NOW)).status, 204);
    const s = JSON.parse(c.calls.at(-1).init.body)[0];
    assert.equal(s.surface, 'ios');
    assert.equal(s.app_ver, '1.3');
  }
  assert.equal((await track(req({ ...body, surface: 'web' }, 'capacitor://localhost'), env, no, NOW)).status, 400, '앱 출처는 web 이라 할 수 없다');
});

test('크기, 줄 수, 기기 번호가 틀리면 400 이나 413', async () => {
  const no = async () => { throw new Error('should not call'); };
  assert.equal((await track(req({ device: 'x', rows: [ev('visit')] }), env, no, NOW)).status, 400);
  assert.equal((await track(req({ device: DEV, rows: [] }), env, no, NOW)).status, 400);
  assert.equal((await track(req({ device: DEV, rows: Array.from({ length: 51 }, () => ev('click')) }), env, no, NOW)).status, 400);
  const big = { device: DEV, rows: [ev('js_error', { stack: 'x'.repeat(70000) })] };
  assert.equal((await track(req(big), env, no, NOW)).status, 413);
});

test('한도를 넘으면 퍼널 기록만 남기고 누름과 자세한 기록을 버린다', async () => {
  const { calls, f } = recorder();
  const lim = { ...env, TRACK_LIMIT: { limit: async ({ key }) => ({ success: key.startsWith('ess:') }) } };
  const body = { device: DEV, rows: [ev('click'), ev('scroll', { pct: 50 }), ev('passage_done'), ev('signup', { method: 'kakao' }), ev('perf')] };
  await track(req(body), lim, f, NOW);
  assert.deepEqual(JSON.parse(calls.at(-1).init.body).map((r) => r.name), ['passage_done', 'signup']);
  for (const x of ESSENTIAL) assert.ok(NAMES.has(x), x + ' 는 사전에 있어야 한다');
});

test('기기 시각: 미래나 보류 아닌 과거는 받은 시각, 보류 줄은 기기 시각을 믿는다', () => {
  const base = { device: DEV, surface: 'web', app_ver: null, flags: [] };
  assert.equal(row({ ...ev('visit'), at: NOW + 3600e3 }, base, NOW).at, new Date(NOW).toISOString());
  assert.equal(row({ ...ev('visit'), at: NOW - 3600e3 }, base, NOW).at, new Date(NOW).toISOString());
  const q = row({ ...ev('visit'), at: NOW - 3600e3, flags: ['queued'] }, base, NOW);
  assert.equal(q.at, new Date(NOW - 3600e3).toISOString());
  assert.deepEqual(q.flags, ['queued']);
  assert.equal(row({ ...ev('visit'), at: NOW - 40 * 864e5, flags: ['queued'] }, base, NOW), null, '30일 넘은 줄은 버림');
});

test('봇, 시험, 운영자 표시', () => {
  const mk = (h) => new Request('https://x', { headers: { Origin: SITE, ...h } });
  assert.deepEqual(head({ device: DEV, flags: ['op'] }, mk({ 'User-Agent': 'Mozilla/5.0 iPhone' })).flags, ['op']);
  assert.deepEqual(head({ device: DEV }, mk({ 'User-Agent': 'Googlebot/2.1' })).flags, ['bot']);
  assert.deepEqual(head({ device: DEV }, mk({ 'x-dkh-test': '1' })).flags, ['test']);
});

test('유입 종류는 Worker 가 정한다', () => {
  assert.equal(source({ utm: { source: 'mail', medium: 'email' } }, 'web'), 'mail');
  assert.equal(source({ click_id: true }, 'web'), 'ad');
  assert.equal(source({ ref_host: 'm.search.naver.com' }, 'web'), 'search');
  assert.equal(source({ ref_host: 'www.google.co.kr' }, 'web'), 'search');
  assert.equal(source({ ref_host: 'l.instagram.com' }, 'web'), 'social');
  assert.equal(source({}, 'web'), 'direct');
  assert.equal(source({}, 'ios'), 'app');
  const { f, calls } = recorder();
  return track(req({ device: DEV, rows: [ev('visit', { src: 'ad', ref_host: 'www.google.com' })] }), env, f, NOW).then(() => {
    assert.equal(JSON.parse(calls.at(-1).init.body)[0].props.src, 'search', '기기가 보낸 src 는 쓰지 않는다');
  });
});

const SEC = 'd'.repeat(32);
const own = async (sec = SEC) => ({ 'dkh_device?device=eq.': async () => new Response(JSON.stringify([{ kh: await sha256hex(sec) }])) });

test('identify: 토큰이 없거나 틀리면 버리고, 맞으면 그 토큰의 사용자로만 잇는다', async () => {
  const UID = '11111111-2222-4333-8444-555555555555';
  const body = { device: DEV, sec: SEC, rows: [ev('identify', {}, { user_id: '99999999-2222-4333-8444-555555555555' }), ev('login', { method: 'kakao' })] };
  let c = recorder({ '/auth/v1/user': () => new Response('{}', { status: 401 }) });
  await track(req({ ...body, token: 'x'.repeat(40) }), env, c.f, NOW);
  assert.deepEqual(JSON.parse(c.calls.at(-1).init.body).map((r) => r.name), ['login'], '남의 토큰이나 틀린 토큰');
  assert.ok(!c.calls.some((x) => x.url.includes('dkh_identity')));
  c = recorder();
  await track(req(body), env, c.f, NOW);
  assert.ok(!c.calls.some((x) => x.url.includes('auth/v1') || x.url.includes('dkh_identity')), '토큰 없음');
  c = recorder({ '/auth/v1/user': () => new Response(JSON.stringify({ id: UID })), ...(await own()) });
  await track(req({ ...body, token: 'x'.repeat(40) }), env, c.f, NOW);
  const auth = c.calls.find((x) => x.url.includes('/auth/v1/user'));
  assert.equal(auth.init.headers.Authorization, 'Bearer ' + 'x'.repeat(40));
  const link = JSON.parse(c.calls.find((x) => x.url.includes('dkh_identity')).init.body);
  assert.deepEqual(link, { device: DEV, surface: 'web', user_id: UID });
  assert.equal(JSON.parse(c.calls.at(-1).init.body)[0].user_id, UID, '기기가 보낸 user_id 가 아니라 토큰의 사용자');
});

test('forget: 비밀값 해시가 맞을 때만 지운다', async () => {
  const secret = 'c'.repeat(32);
  const kh = await sha256hex(secret);
  const fr = (b) => new Request('https://api.dokhaehanip.com/track/forget', { method: 'POST', headers: { Origin: SITE }, body: JSON.stringify(b) });
  let c = recorder({ 'dkh_device?device=eq.': () => new Response(JSON.stringify([{ kh }])) });
  assert.equal((await forget(fr({ device: DEV, secret: 'd'.repeat(32) }), env, c.f)).status, 403);
  assert.ok(!c.calls.some((x) => x.init.method === 'DELETE'));
  c = recorder({ 'select=kh': () => new Response(JSON.stringify([{ kh }])) });
  assert.equal((await forget(fr({ device: DEV, secret }), env, c.f)).status, 204);
  assert.deepEqual(c.calls.filter((x) => x.init.method === 'DELETE').map((x) => x.url.split('/rest/v1/')[1]),
    [`dkh_track?device=eq.${DEV}`, `dkh_device?device=eq.${DEV}`]);
  assert.equal((await forget(fr({ device: DEV, secret: 'x' }), env, c.f)).status, 400);
  const bad = new Request('https://x/track/forget', { method: 'POST', headers: { Origin: 'https://evil.example' }, body: '{}' });
  assert.equal((await forget(bad, env, c.f)).status, 403);
});

test('기기 비밀값 해시는 처음 값만 남도록 보낸다', async () => {
  const { calls, f } = recorder();
  await track(req({ device: DEV, kh: 'e'.repeat(64), rows: [ev('visit')] }), env, f, NOW);
  const d = calls.find((x) => x.url.includes('dkh_device'));
  assert.match(d.init.headers.Prefer, /ignore-duplicates/);
  assert.deepEqual(JSON.parse(d.init.body), { device: DEV, kh: 'e'.repeat(64) });
});

test('한도를 넘으면 퍼널 기록도 묶음마다 5줄, 긴 글은 120자, 퍼널 한도까지 넘으면 모두 버린다', async () => {
  let r = recorder();
  const lim = { ...env, TRACK_LIMIT: { limit: async ({ key }) => ({ success: key.startsWith('ess:') }) } };
  const rows = Array.from({ length: 50 }, () => ev('visit', { msg: 'x'.repeat(600) }));
  await track(req({ device: DEV, rows }), lim, r.f, NOW);
  const got = JSON.parse(r.calls.at(-1).init.body);
  assert.equal(got.length, 5);
  assert.equal(got[0].props.msg.length, 120);
  r = recorder();
  const res = await track(req({ device: DEV, rows }), { ...env, TRACK_LIMIT: { limit: async () => ({ success: false }) } }, r.f, NOW);
  assert.equal(res.status, 204);
  assert.ok(!r.calls.some((c) => c.url.includes('dkh_track')), '퍼널 한도까지 넘으면 넣지 않는다');
});

test('숫자 칸은 형을 본다: 정수 칸은 정수만, x, y 는 0~1 만', () => {
  const base = { device: DEV, surface: 'web', app_ver: null, flags: [] };
  const p = row(ev('click', { vw: 'abc', py: 1.5, x: 'z', y: 2, px: 300, sy: 10, el: 'a' }), base, NOW).props;
  assert.deepEqual(p, { px: 300, sy: 10, el: 'a' });
  const q = row(ev('page_leave', { scroll_max: 'x', visible_ms: 1200, pct: 50.5 }), base, NOW).props;
  assert.deepEqual(q, { visible_ms: 1200 });
  assert.equal(row(ev('click', { x: 0.25 }), base, NOW).props.x, 0.25);
});

test('비밀값 해시를 못 넣으면 502 로 돌려 다시 보내게 한다', async () => {
  const { f } = recorder({ dkh_device: () => new Response('x', { status: 500 }) });
  const res = await track(req({ device: DEV, kh: 'e'.repeat(64), rows: [ev('visit')] }), env, f, NOW);
  assert.equal(res.status, 502);
});

test('identify: 기기 비밀값이 없거나 그 기기의 처음 해시와 다르면 잇지 않는다(남의 기기 번호만 아는 경우)', async () => {
  const UID = '11111111-2222-4333-8444-555555555555';
  const user = { '/auth/v1/user': () => new Response(JSON.stringify({ id: UID })) };
  for (const [sec, answers] of [[undefined, {}], ['e'.repeat(32), await own(SEC)], ['xyz', {}]]) {
    const c = recorder({ ...user, ...answers });
    await track(req({ device: DEV, sec, token: 'x'.repeat(40), rows: [ev('identify'), ev('visit')] }), env, c.f, NOW);
    assert.ok(!c.calls.some((x) => x.url.includes('dkh_identity')), String(sec));
    assert.deepEqual(JSON.parse(c.calls.at(-1).init.body).map((r) => r.name), ['visit']);
  }
});

test('잇기 표에 못 넣으면 identify 줄도 넣지 않는다', async () => {
  const { calls, f } = recorder({
    ...(await own()),
    '/auth/v1/user': () => new Response(JSON.stringify({ id: '11111111-1111-1111-1111-111111111111' }), { status: 200 }),
    dkh_identity: () => new Response('x', { status: 500 }),
  });
  await track(req({ device: DEV, sec: SEC, token: 't'.repeat(40), rows: [ev('identify'), ev('visit')] }), env, f, NOW);
  const ins = calls.find((c) => c.url.includes('dkh_track'));
  assert.deepEqual(JSON.parse(ins.init.body).map((r) => r.name), ['visit']);
});
