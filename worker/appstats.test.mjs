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
