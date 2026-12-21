// node --test worker/  (의존 없음)
import test from 'node:test';
import assert from 'node:assert/strict';
import { events, row, reply, sbHeaders } from './events.js';

const SITE = 'https://dokhaehanip.com';
const VID = 'a'.repeat(32);
const env = { SUPABASE_SERVICE_ROLE_KEY: 'sb_secret_x' };
const req = (body, origin = SITE, method = 'POST') => new Request('https://api.dokhaehanip.com/events', {
  method, headers: { Origin: origin, 'Content-Type': 'text/plain;charset=UTF-8', 'CF-Connecting-IP': '1.2.3.4' }, body,
});
const vote = { kind: 'topic_vote', vid: VID, lang: 'en', day: '2026-11-19', value: 'up', level: 'a', src: 'page' };

test('주제 반응은 같은 방문자, 같은 지문이면 덮어쓰도록 보낸다', async () => {
  const calls = [];
  const r = await events(req(JSON.stringify(vote)), env, async (url, init) => { calls.push({ url, init }); return new Response(null, { status: 201 }); });
  assert.equal(r.status, 204);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), SITE);
  assert.match(calls[0].url, /on_conflict=kind,vid,lang,day$/);
  assert.match(calls[0].init.headers.Prefer, /resolution=merge-duplicates/);
  assert.equal(calls[0].init.headers.apikey, 'sb_secret_x');
  assert.equal(calls[0].init.headers.Authorization, undefined);  // 새 형식 키는 apikey 만
  const sent = JSON.parse(calls[0].init.body);
  assert.deepEqual({ ...sent, at: undefined }, { kind: 'topic_vote', vid: VID, value: 'up', lang: 'en', day: '2026-11-19', level: 'a', src: 'page', at: undefined });
});

test('다른 출처, GET, 비밀값 없음, 횟수 초과는 DB 를 부르지 않는다', async () => {
  const no = async () => { throw new Error('should not call'); };
  assert.equal((await events(req(JSON.stringify(vote), 'https://evil.example'), env, no)).status, 403);
  assert.equal((await events(new Request('https://api.dokhaehanip.com/events', { headers: { Origin: SITE } }), env, no)).status, 405);
  assert.equal((await events(req(JSON.stringify(vote)), {}, no)).status, 500);
  const limited = { ...env, EVENTS_LIMIT: { limit: async ({ key }) => ({ success: key !== '1.2.3.4' }) } };
  assert.equal((await events(req(JSON.stringify(vote)), limited, no)).status, 429);
});

test('틀린 값은 400', async () => {
  const no = async () => { throw new Error('should not call'); };
  const bad = [
    'nope', JSON.stringify({ ...vote, kind: 'drop' }), JSON.stringify({ ...vote, vid: 'x' }), JSON.stringify({ ...vote, value: 'meh' }),
    JSON.stringify({ ...vote, lang: 'fr' }), JSON.stringify({ ...vote, day: '2026-13-01' }), JSON.stringify({ ...vote, day: undefined }),
    JSON.stringify({ kind: 'lang_request', vid: VID, value: '<script>' }), JSON.stringify({ kind: 'lang_request', vid: VID, value: 'x'.repeat(21) }),
    JSON.stringify({ kind: 'feedback', vid: VID, value: 'other' }), 'x'.repeat(2000),
  ];
  for (const b of bad) assert.equal((await events(req(b), env, no)).status, 400, b.slice(0, 40));
});

test('언어 요청과 건의는 언어, 날짜 없이 한 줄씩', () => {
  assert.deepEqual(row({ kind: 'lang_request', vid: VID, value: ' 스페인어 ', lang: 'en', day: '2026-11-19', src: 'landing' }),
    { kind: 'lang_request', vid: VID, value: '스페인어', lang: null, day: null, level: null, src: 'landing' });
  assert.equal(row({ kind: 'feedback', vid: VID, value: 'bug', src: 'Bad Src!' }).src, null);
});

const no = async () => { throw new Error('should not call'); };
const ok = (calls) => async (url, init) => { calls.push({ url, init }); return new Response(null, { status: 201 }); };

test('PUT, DELETE, OPTIONS 는 405, 출처 머리말 없음, DB 를 부르지 않는다', async () => {
  for (const m of ['PUT', 'DELETE', 'OPTIONS']) {
    const r = await events(req(JSON.stringify(vote), SITE, m), env, no);
    assert.equal(r.status, 405, m);
    assert.equal(r.headers.get('Access-Control-Allow-Origin'), null, m);
  }
});

test('Origin 없음, capacitor://localhost 는 403', async () => {
  const bare = new Request('https://api.dokhaehanip.com/events', { method: 'POST', body: JSON.stringify(vote) });
  assert.equal((await events(bare, env, no)).status, 403);
  assert.equal((await events(req(JSON.stringify(vote), 'capacitor://localhost'), env, no)).status, 403);
});

test('본문이 객체가 아니거나 비면 400', async () => {
  for (const b of ['null', '[]', '"x"', '{}', '']) assert.equal((await events(req(b), env, no)).status, 400, JSON.stringify(b));
});

test('본문 길이 경계: 1024자는 204, 1025자는 400', async () => {
  const make = (n) => {
    const base = JSON.stringify({ ...vote, pad: '' }).length;
    return JSON.stringify({ ...vote, pad: 'x'.repeat(n - base) });
  };
  const exact = make(1024), over = make(1025);
  assert.equal(exact.length, 1024);
  assert.equal(over.length, 1025);
  const calls = [];
  assert.equal((await events(req(exact), env, ok(calls))).status, 204);
  assert.equal(calls.length, 1);
  assert.equal((await events(req(over), env, no)).status, 400);
});

test('값이 문자열이 아니거나 vid 가 대문자면 400', async () => {
  const bad = [
    JSON.stringify({ ...vote, value: 1 }), JSON.stringify({ ...vote, value: null }),
    JSON.stringify({ ...vote, vid: 'A'.repeat(32) }),
  ];
  for (const b of bad) assert.equal((await events(req(b), env, no)).status, 400, b);
});

test('lang_request 값 검사: 제어 문자, 꺾쇠, 빈칸만은 400, 20자는 받는다', async () => {
  const lr = (value) => JSON.stringify({ kind: 'lang_request', vid: VID, value });
  for (const v of ['a\u0000b', 'a\u007fb', 'a>b', '   ']) assert.equal((await events(req(lr(v)), env, no)).status, 400, JSON.stringify(v));
  const calls = [];
  assert.equal((await events(req(lr('x'.repeat(20))), env, ok(calls))).status, 204);
  assert.equal(JSON.parse(calls[0].init.body).value, 'x'.repeat(20));
});

test('topic_vote: down 은 받고, level c 는 null, level 없어도 받는다', async () => {
  assert.equal(row({ ...vote, value: 'down' }).value, 'down');
  const c = row({ ...vote, level: 'c' });
  assert.ok(c);
  assert.equal(c.level, null);
  const { level, ...noLevel } = vote;
  assert.equal(row(noLevel).level, null);
  const calls = [];
  assert.equal((await events(req(JSON.stringify({ ...vote, level: 'c' })), env, ok(calls))).status, 204);
  assert.equal(JSON.parse(calls[0].init.body).level, null);
  assert.equal((await events(req(JSON.stringify(noLevel)), env, ok([]))).status, 204);
});

test('feedback: idea, bug 둘 다 받고 lang, day 는 null', () => {
  for (const value of ['idea', 'bug']) {
    const r = row({ kind: 'feedback', vid: VID, value, lang: 'en', day: '2026-11-19' });
    assert.equal(r.value, value);
    assert.equal(r.lang, null);
    assert.equal(r.day, null);
  }
});

test('DB 로 보내는 줄에 at 이 ISO 시각으로 들어간다', async () => {
  const calls = [];
  await events(req(JSON.stringify(vote)), env, ok(calls));
  assert.match(JSON.parse(calls[0].init.body).at, /^\d{4}-\d\d-\d\dT/);
});

test('fetch 가 던지면 502, 출처 머리말은 사이트 주소', async () => {
  const r = await events(req(JSON.stringify(vote)), env, async () => { throw new Error('net'); });
  assert.equal(r.status, 502);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), SITE);
});

test('예전 JWT 형식 키는 Authorization 도 보낸다', async () => {
  const calls = [];
  await events(req(JSON.stringify(vote)), { SUPABASE_SERVICE_ROLE_KEY: 'eyJabc' }, ok(calls));
  assert.equal(calls[0].init.headers.Authorization, 'Bearer eyJabc');
  assert.equal(calls[0].init.headers.apikey, 'eyJabc');
  assert.equal(sbHeaders('sb_x', 'p').Authorization, undefined);
});

test('SITE_ORIGIN 이 있으면 그 출처만 받는다', async () => {
  const local = 'http://localhost:8080';
  const e = { ...env, SITE_ORIGIN: local };
  const r = await events(req(JSON.stringify(vote), local), e, ok([]));
  assert.equal(r.status, 204);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), local);
  assert.equal((await events(req(JSON.stringify(vote), SITE), e, no)).status, 403);
});

test('횟수 제한 key 는 IP 없으면 none, 429 에도 사이트 출처 머리말', async () => {
  const keys = [];
  const limited = { ...env, EVENTS_LIMIT: { limit: async ({ key }) => { keys.push(key); return { success: false }; } } };
  const bare = new Request('https://api.dokhaehanip.com/events', { method: 'POST', headers: { Origin: SITE }, body: JSON.stringify(vote) });
  const r = await events(bare, limited, no);
  assert.deepEqual(keys, ['none']);
  assert.equal(r.status, 429);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), SITE);
});

test('reply 머리말', () => {
  const a = reply(204, SITE);
  assert.equal(a.headers.get('Cache-Control'), 'no-store');
  assert.equal(a.headers.get('Vary'), 'Origin');
  assert.equal(a.headers.get('Access-Control-Allow-Origin'), SITE);
  const b = reply(405);
  assert.equal(b.headers.get('Vary'), null);
  assert.equal(b.headers.get('Access-Control-Allow-Origin'), null);
});

test('DB 가 거절하면 502', async () => {
  const r = await events(req(JSON.stringify(vote)), env, async () => new Response('x', { status: 400 }));
  assert.equal(r.status, 502);
});
