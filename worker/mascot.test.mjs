// node --test worker/  (의존 없음)
import test from 'node:test';
import assert from 'node:assert/strict';
import { mascot } from './mascot.js';

const SITE = 'https://dokhaehanip.com';
const APP = 'capacitor://localhost';
const ID = '123e4567-e89b-42d3-a456-426614174000';
const env = { SUPABASE_SERVICE_ROLE_KEY: 'sb_secret_x' };
const req = (method = 'GET', body, { origin = SITE, auth = 'Bearer tok' } = {}) => {
  const headers = { 'CF-Connecting-IP': '1.2.3.4' };
  if (origin) headers.Origin = origin;
  if (auth) headers.Authorization = auth;
  return new Request('https://api.dokhaehanip.com/mascot', { method, headers, body });
};
// 가짜 Supabase. 토큰 확인은 authRes, 표 읽기는 rows, 표 쓰기는 writeStatus 로 답한다
function fake({ authRes, rows = [], writeStatus = 201 } = {}) {
  const calls = [];
  const impl = async (url, init) => {
    calls.push({ url, init });
    if (url.includes('/auth/v1/user')) return authRes || new Response(JSON.stringify({ id: ID }), { status: 200 });
    if (init.method === 'POST') return new Response(null, { status: writeStatus });
    return new Response(JSON.stringify(rows), { status: 200 });
  };
  return { calls, impl };
}
const table = (calls) => calls.filter((c) => c.url.includes('mascot_prefs'));
const never = async () => { throw new Error('should not call'); };

test('허용하지 않은 Origin 은 403', async () => {
  assert.equal((await mascot(req('GET', undefined, { origin: 'https://evil.example' }), env, never)).status, 403);
  assert.equal((await mascot(req('GET', undefined, { origin: null }), env, never)).status, 403);
});

test('사이트와 앱 출처의 OPTIONS 는 204', async () => {
  for (const o of [SITE, APP]) {
    const r = await mascot(req('OPTIONS', undefined, { origin: o, auth: null }), env, never);
    assert.equal(r.status, 204);
    assert.equal(r.headers.get('Access-Control-Allow-Origin'), o);
    assert.match(r.headers.get('Access-Control-Allow-Headers'), /Authorization/);
    assert.equal(r.headers.get('Access-Control-Allow-Methods'), 'GET, PUT, OPTIONS');
  }
});

test('POST, DELETE 는 405', async () => {
  assert.equal((await mascot(req('POST', '{}'), env, never)).status, 405);
  assert.equal((await mascot(req('DELETE'), env, never)).status, 405);
});

test('횟수 초과 429, 비밀값 없음 500', async () => {
  const limited = { ...env, EVENTS_LIMIT: { limit: async ({ key }) => ({ success: key !== '1.2.3.4' }) } };
  assert.equal((await mascot(req(), limited, never)).status, 429);
  assert.equal((await mascot(req(), {}, never)).status, 500);
});

test('Authorization 이 없으면 401 이고 아무것도 부르지 않는다', async () => {
  const f = fake();
  const r = await mascot(req('GET', undefined, { auth: null }), env, f.impl);
  assert.equal(r.status, 401);
  assert.equal(f.calls.length, 0);
  assert.equal(r.headers.get('Cache-Control'), 'no-store');
});

test('토큰 확인이 200 이 아니거나 id 가 uuid 가 아니면 401, 표는 부르지 않는다', async () => {
  for (const authRes of [new Response('x', { status: 401 }), new Response(JSON.stringify({ id: 'nope' }), { status: 200 })]) {
    const f = fake({ authRes });
    assert.equal((await mascot(req(), env, f.impl)).status, 401);
    assert.equal(table(f.calls).length, 0);
  }
});

test('토큰 확인 호출이 던지면 502', async () => {
  assert.equal((await mascot(req(), env, async () => { throw new Error('down'); })).status, 502);
});

test('GET: 줄이 없으면 빈 prefs, 있으면 그대로', async () => {
  let f = fake();
  let r = await mascot(req(), env, f.impl);
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('Cache-Control'), 'no-store');
  assert.deepEqual(await r.json(), { prefs: {} });
  assert.match(table(f.calls)[0].url, new RegExp(`mascot_prefs\\?user_id=eq\\.${ID}&select=prefs$`));
  assert.equal(f.calls[0].init.headers.Authorization, 'Bearer tok');
  assert.equal(f.calls[0].init.headers.apikey, 'sb_secret_x');
  f = fake({ rows: [{ prefs: { color: 'blue', hat: 'cap' } }] });
  r = await mascot(req(), env, f.impl);
  assert.equal(r.status, 200);
  assert.deepEqual(await r.json(), { prefs: { color: 'blue', hat: 'cap' } });
});

test('GET: Supabase 가 실패하면 502', async () => {
  const impl = async (url) => (url.includes('/auth/') ? new Response(JSON.stringify({ id: ID }), { status: 200 }) : new Response('x', { status: 500 }));
  assert.equal((await mascot(req(), env, impl)).status, 502);
});

test('PUT: 204 이고 user_id 는 토큰 확인 응답의 id', async () => {
  const f = fake();
  const r = await mascot(req('PUT', JSON.stringify({ prefs: { color: 'blue', hat: 'cap' } })), env, f.impl);
  assert.equal(r.status, 204);
  const w = table(f.calls)[0];
  assert.match(w.url, /mascot_prefs\?on_conflict=user_id$/);
  assert.match(w.init.headers.Prefer, /resolution=merge-duplicates,return=minimal/);
  const sent = JSON.parse(w.init.body);
  assert.equal(sent.user_id, ID);
  assert.deepEqual(sent.prefs, { color: 'blue', hat: 'cap' });
  assert.ok(sent.at);
});

test('PUT: 본문의 user_id 는 쓰지 않는다', async () => {
  const f = fake();
  const evil = '00000000-0000-4000-8000-000000000000';
  const r = await mascot(req('PUT', JSON.stringify({ user_id: evil, prefs: { color: 'blue', user_id: 'x' } })), env, f.impl);
  assert.equal(r.status, 400); // prefs 칸 이름에 밑줄은 못 쓴다
  const r2 = await mascot(req('PUT', JSON.stringify({ user_id: evil, prefs: { color: 'blue' } })), env, f.impl);
  assert.equal(r2.status, 204);
  assert.equal(JSON.parse(table(f.calls)[0].init.body).user_id, ID);
});

test('PUT: 빈 객체는 받는다(초기화)', async () => {
  const f = fake();
  assert.equal((await mascot(req('PUT', '{"prefs":{}}'), env, f.impl)).status, 204);
});

test('PUT: 틀린 본문은 400 이고 표에 쓰지 않는다', async () => {
  const nine = Object.fromEntries('abcdefghi'.split('').map((c) => [c, 'x']));
  const bad = [
    JSON.stringify({ prefs: nine }),
    JSON.stringify({ prefs: { Color: 'blue' } }),
    JSON.stringify({ prefs: { color: '<b>' } }),
    JSON.stringify({ prefs: { color: 1 } }),
    JSON.stringify({ prefs: ['blue'] }),
    // 다른 규칙에는 맞고 길이만 넘는 본문
    JSON.stringify({ prefs: { color: 'blue' } }) + ' '.repeat(1100),
    'nope',
  ];
  for (const b of bad) {
    const f = fake();
    assert.equal((await mascot(req('PUT', b), env, f.impl)).status, 400, b.slice(0, 40));
    assert.equal(table(f.calls).length, 0, b.slice(0, 40));
  }
});

test('PUT: Supabase 쓰기가 실패하면 502', async () => {
  const f = fake({ writeStatus: 500 });
  assert.equal((await mascot(req('PUT', '{"prefs":{"color":"blue"}}'), env, f.impl)).status, 502);
});
