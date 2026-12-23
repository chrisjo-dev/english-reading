// node --test worker/index.test.mjs : 경로별 처리기 연결(index.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './index.js';
import { CRON_PUBLISHED } from './watch.js';

const API = 'https://api.dokhaehanip.com';
const SITE = 'https://dokhaehanip.com';
const APP = 'capacitor://localhost';
const req = (path, method = 'GET', origin, body) =>
  new Request(API + path, { method, headers: origin ? { Origin: origin } : {}, body });
function kv() {
  const m = new Map();
  return { get: async (k) => (m.has(k) ? m.get(k) : null), put: async (k, v) => { m.set(k, v); }, m };
}

test('/kakao/token 은 카카오 토큰 처리기로 간다(OPTIONS 204, POST, OPTIONS)', async () => {
  const res = await worker.fetch(req('/kakao/token', 'OPTIONS', SITE), {});
  assert.equal(res.status, 204);
  assert.equal(res.headers.get('Access-Control-Allow-Methods'), 'POST, OPTIONS');
});

test('/kakao/app 은 앱 로그인 되돌림 처리기로 간다', async () => {
  const none = await worker.fetch(req('/kakao/app'), {});
  assert.equal(none.status, 400);
  const state = 'a'.repeat(32);
  const denied = await worker.fetch(req(`/kakao/app?state=${state}&error=access_denied`), {});
  assert.equal(denied.status, 302);
  assert.ok(denied.headers.get('Location').startsWith('dokhaehanip://auth?'));
});

test('/events 는 사이트 출처만 받는다', async () => {
  const ok = await worker.fetch(req('/events', 'POST', SITE, '{}'), {});
  assert.equal(ok.status, 500);
  assert.equal(ok.headers.get('Access-Control-Allow-Origin'), SITE);
  const bad = await worker.fetch(req('/events', 'POST', APP, '{}'), {});
  assert.equal(bad.status, 403);
});

test('/app/stats 는 앱 출처만 받는다', async () => {
  const env = { SUPABASE_SERVICE_ROLE_KEY: 'x' };
  const body = 'x'.repeat(1025);
  const res = await worker.fetch(req('/app/stats', 'POST', APP, body), env);
  assert.equal(res.status, 400);
  const bad = await worker.fetch(req('/app/stats', 'POST', SITE, body), env);
  assert.equal(bad.status, 403);
});

test('/apple/revoke 는 /app/stats 와 다른 처리기로 간다', async () => {
  const env = { SUPABASE_SERVICE_ROLE_KEY: 'x' };
  const body = 'x'.repeat(1025);
  const res = await worker.fetch(req('/apple/revoke', 'POST', APP, body), env);
  assert.equal(res.status, 500); // Apple 비밀값이 없다
  const stats = await worker.fetch(req('/app/stats', 'POST', APP, body), env);
  assert.notEqual(res.status, stats.status);
});

test('/mascot 은 마스코트 처리기로 간다', async () => {
  const res = await worker.fetch(req('/mascot', 'OPTIONS', SITE), {});
  assert.equal(res.status, 204);
  assert.equal(res.headers.get('Access-Control-Allow-Methods'), 'GET, PUT, OPTIONS');
});

test('모르는 경로는 404 Not Found, no-store', async () => {
  for (const p of ['/', '/x', '/events/', '/EVENTS', '/kakao']) {
    const res = await worker.fetch(req(p), {});
    assert.equal(res.status, 404, p);
    assert.equal(await res.text(), 'Not Found', p);
    assert.equal(res.headers.get('Cache-Control'), 'no-store', p);
  }
});

test('쿼리가 붙어도 경로로 처리기를 고른다', async () => {
  const res = await worker.fetch(req('/mascot?x=1', 'OPTIONS', SITE), {});
  assert.equal(res.status, 204);
});

test('scheduled: cron 에 따라 waitUntil 횟수가 다르고 던지지 않는다', async () => {
  const orig = globalThis.fetch, urls = [];
  globalThis.fetch = async (url) => { urls.push(String(url)); return new Response('err', { status: 500 }); };
  try {
    for (const [cron, n] of [['*/5 * * * *', 1], [CRON_PUBLISHED, 3], ['0 * * * *', 1]]) {
      const ps = [];
      const ctx = { waitUntil: (p) => ps.push(p) };
      await worker.scheduled({ cron }, { ALERTS: kv() }, ctx);
      assert.equal(ps.length, n, cron);
      await Promise.all(ps);
    }
  } finally { globalThis.fetch = orig; }
  assert.ok(urls.length > 0);
  assert.ok(urls.every((u) => u.startsWith('https://dokhaehanip.com/')));
});
