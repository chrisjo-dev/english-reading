// node --test worker/  (의존 없음)
import test from 'node:test';
import assert from 'node:assert/strict';
import { appStats, row, prune } from './appstats.js';

const APP = 'capacitor://localhost';
const NOW = new Date('2026-12-21T03:27:41.123Z');
const env = { SUPABASE_SERVICE_ROLE_KEY: 'sb_secret_x' };
const ok = { iid: 'b'.repeat(32), day: '2026-12-21', ver: '1.1', lang: 'en', read_ids: ['en/2026-12-21', 'en/2026-12-21'], drilled: true, reviewed: 14, words: 186, reads: 23, streak: 3, remind: true };
const req = (body, origin = APP, method = 'POST') => new Request('https://api.dokhaehanip.com/app/stats', {
  method, headers: { Origin: origin, 'Content-Type': 'text/plain;charset=UTF-8', 'CF-Connecting-IP': '1.2.3.4' }, body,
});

test('같은 설치, 같은 날이면 덮어쓰도록 보내고 지문 번호 중복은 줄인다', async () => {
  const calls = [];
  const r = await appStats(req(JSON.stringify(ok)), env, async (url, init) => { calls.push({ url, init }); return new Response(null, { status: 201 }); }, NOW);
  assert.equal(r.status, 204);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), APP);
  assert.match(calls[0].url, /app_days\?on_conflict=iid,day$/);
  assert.match(calls[0].init.headers.Prefer, /resolution=merge-duplicates/);
  const sent = JSON.parse(calls[0].init.body);
  assert.deepEqual(sent.read_ids, ['en/2026-12-21']);
  assert.equal(sent.at, '2026-12-21T03:00:00Z', '받은 시각은 시 단위까지만');
  assert.deepEqual(Object.keys(sent).sort(), ['at', 'day', 'drilled', 'iid', 'lang', 'read_ids', 'reads', 'remind', 'reviewed', 'streak', 'ver', 'words']);
});

test('사이트나 다른 출처, GET, 비밀값 없음, 횟수 초과는 DB 를 부르지 않는다', async () => {
  const no = async () => { throw new Error('should not call'); };
  assert.equal((await appStats(req(JSON.stringify(ok), 'https://dokhaehanip.com'), env, no, NOW)).status, 403);
  assert.equal((await appStats(req(JSON.stringify(ok), null), env, no, NOW)).status, 403);
  assert.equal((await appStats(new Request('https://api.dokhaehanip.com/app/stats', { headers: { Origin: APP } }), env, no, NOW)).status, 405);
  assert.equal((await appStats(req(JSON.stringify(ok)), {}, no, NOW)).status, 500);
  const limited = { ...env, APP_LIMIT: { limit: async ({ key }) => ({ success: key !== '1.2.3.4' }) } };
  assert.equal((await appStats(req(JSON.stringify(ok)), limited, no, NOW)).status, 429);
  assert.equal((await appStats(req('x'.repeat(1025)), env, no, NOW)).status, 400);
});

test('틀린 값은 버린다', () => {
  const bad = [
    { iid: 'x' }, { day: '2026-12-25' }, { day: '2026-13-01' }, { ver: 'v1' }, { lang: 'fr' },
    { read_ids: ['../etc'] }, { read_ids: Array(11).fill('en/2026-12-21') }, { read_ids: 'en/2026-12-21' },
    { drilled: 'yes' }, { remind: 1 }, { reviewed: -1 }, { words: 1.5 }, { reads: 100001 }, { streak: '3' }, { name: '조' },
  ];
  for (const b of bad) {
    const o = { ...ok, ...b };
    if ('name' in b) { assert.equal(row(o, NOW).name, undefined, '모르는 칸은 넣지 않는다'); continue; }
    assert.equal(row(o, NOW), null, JSON.stringify(b));
  }
  assert.equal(row({ ...ok, lang: undefined, read_ids: undefined }, NOW).lang, null);
  assert.equal(row({ ...ok, day: '2026-12-20' }, NOW).day, '2026-12-20', '기기 시간대 차이(하루)는 받는다');
});

const no = async () => { throw new Error('should not call'); };
const created = async () => new Response(null, { status: 201 });

test('DB 거절이나 fetch 예외는 502 이고 앱 출처만 허용한다', async () => {
  const r = await appStats(req(JSON.stringify(ok)), env, async () => new Response(null, { status: 500 }), NOW);
  assert.equal(r.status, 502);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), APP);
  const t = await appStats(req(JSON.stringify(ok)), env, async () => { throw new Error('down'); }, NOW);
  assert.equal(t.status, 502);
});

test('JSON 이 아니거나 객체가 아닌 본문은 400 이고 DB 를 부르지 않는다', async () => {
  for (const body of ['nope', 'null', '[]', '"x"']) {
    assert.equal((await appStats(req(body), env, no, NOW)).status, 400, body);
  }
});

test('본문 길이는 1024자까지 받고 1025자는 400', async () => {
  const base = JSON.stringify({ ...ok, pad: '' });
  const at1024 = JSON.stringify({ ...ok, pad: 'p'.repeat(1024 - base.length) });
  assert.equal(at1024.length, 1024);
  assert.equal((await appStats(req(at1024), env, created, NOW)).status, 204);
  const at1025 = JSON.stringify({ ...ok, pad: 'p'.repeat(1025 - base.length) });
  assert.equal(at1025.length, 1025);
  assert.equal((await appStats(req(at1025), env, no, NOW)).status, 400);
});

test('키 형식에 따라 머리말이 다르다', async () => {
  const seen = [];
  const f = async (url, init) => { seen.push(init.headers); return new Response(null, { status: 201 }); };
  await appStats(req(JSON.stringify(ok)), { SUPABASE_SERVICE_ROLE_KEY: 'eyJabc' }, f, NOW);
  assert.equal(seen[0].Authorization, 'Bearer eyJabc');
  assert.equal(seen[0].apikey, 'eyJabc');
  await appStats(req(JSON.stringify(ok)), { SUPABASE_SERVICE_ROLE_KEY: 'sb_secret_y' }, f, NOW);
  assert.equal(seen[1].apikey, 'sb_secret_y');
  assert.equal('Authorization' in seen[1], false);
});

test('횟수 제한 key 는 CF-Connecting-IP, 없으면 none 이고 429 에도 앱 출처가 붙는다', async () => {
  const keys = [];
  const limited = { ...env, APP_LIMIT: { limit: async ({ key }) => { keys.push(key); return { success: false }; } } };
  const r = await appStats(req(JSON.stringify(ok)), limited, no, NOW);
  assert.equal(r.status, 429);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), APP);
  const bare = new Request('https://api.dokhaehanip.com/app/stats', { method: 'POST', headers: { Origin: APP }, body: JSON.stringify(ok) });
  assert.equal((await appStats(bare, limited, no, NOW)).status, 429);
  assert.deepEqual(keys, ['1.2.3.4', 'none']);
});

test('PUT, OPTIONS 는 405 이고 CORS 머리말이 없다', async () => {
  for (const m of ['PUT', 'OPTIONS']) {
    const r = await appStats(req(JSON.stringify(ok), APP, m), env, no, NOW);
    assert.equal(r.status, 405, m);
    assert.equal(r.headers.get('Access-Control-Allow-Origin'), null, m);
  }
});

test('row 날짜 창', () => {
  assert.equal(row({ ...ok, day: '2026-12-22' }, NOW).day, '2026-12-22');
  assert.equal(row({ ...ok, day: '2026-12-19' }, NOW), null);
  assert.equal(row({ ...ok, day: '2026-12-24' }, NOW), null);
});

test('row 버전', () => {
  assert.equal(row({ ...ok, ver: '1.1.1' }, NOW).ver, '1.1.1');
  for (const ver of ['1', '1.2.3.4', '1.1a']) assert.equal(row({ ...ok, ver }, NOW), null, ver);
});

test('row 상한 경계', () => {
  const max = { reviewed: 5000, words: 100000, reads: 100000, streak: 10000 };
  const r = row({ ...ok, ...max }, NOW);
  for (const [k, v] of Object.entries(max)) {
    assert.equal(r[k], v, k);
    assert.equal(row({ ...ok, [k]: v + 1 }, NOW), null, k);
  }
});

test('row 지문 번호', () => {
  const ten = Array.from({ length: 10 }, (_, i) => `en/2026-12-${String(10 + i).padStart(2, '0')}`);
  assert.equal(row({ ...ok, read_ids: ten }, NOW).read_ids.length, 10);
  assert.equal(row({ ...ok, read_ids: ['en/2026-12-21', 3] }, NOW), null);
  assert.equal(row({ ...ok, read_ids: ['fr/2026-12-21'] }, NOW), null);
});

test('row 설치 번호와 비객체', () => {
  assert.equal(row({ ...ok, iid: 'B'.repeat(32) }, NOW), null);
  assert.equal(row({ ...ok, iid: 'b'.repeat(31) }, NOW), null);
  assert.equal(row(null, NOW), null);
  assert.equal(row('x', NOW), null);
});

test('row 는 lang 을 그대로 담는다', () => {
  for (const lang of ['ja', 'de']) assert.equal(row({ ...ok, lang }, NOW).lang, lang);
});

test('prune 은 DB 거절이면 false, 머리말을 맞게 보내고, fetch 예외는 그대로 던진다', async () => {
  const calls = [];
  assert.equal(await prune(env, async (url, init) => { calls.push(init); return new Response(null, { status: 500 }); }, NOW), false);
  assert.equal(calls[0].headers.apikey, 'sb_secret_x');
  assert.equal(calls[0].headers.Prefer, 'return=minimal');
  await assert.rejects(prune(env, async () => { throw new Error('down'); }, NOW), /down/);
});

test('보관 기간 정리는 2년 전보다 오래된 줄만 지운다', async () => {
  const calls = [];
  assert.equal(await prune(env, async (url, init) => { calls.push({ url, init }); return new Response(null, { status: 204 }); }, NOW), true);
  assert.equal(calls[0].init.method, 'DELETE');
  assert.match(calls[0].url, /app_days\?day=lt\.2024-12-21$/);
  assert.equal(await prune({}, async () => { throw new Error('no'); }, NOW), false);
});

test('안드로이드 앱(https://localhost)도 받고, 그 출처로 답한다', async () => {
  const r = await appStats(req(JSON.stringify(ok), 'https://localhost'), env, async () => new Response(null, { status: 201 }), NOW);
  assert.equal(r.status, 204);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), 'https://localhost');
  assert.equal((await appStats(req(JSON.stringify(ok), 'http://localhost'), env, async () => new Response(null, { status: 201 }), NOW)).status, 403);
});
