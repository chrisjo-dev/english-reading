// node --test worker/
import test from 'node:test';
import assert from 'node:assert/strict';
import { appleRevoke, clientSecret } from './apple.js';

const pair = await crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
const pkcs8 = Buffer.from(await crypto.subtle.exportKey('pkcs8', pair.privateKey)).toString('base64');
const env = { APPLE_TEAM_ID: 'TEAM', APPLE_KEY_ID: 'KID', APPLE_PRIVATE_KEY: `-----BEGIN PRIVATE KEY-----\n${pkcs8}\n-----END PRIVATE KEY-----` };
const req = (body, origin = 'capacitor://localhost', method = 'POST') => new Request('https://api.dokhaehanip.com/apple/revoke', { method, headers: { Origin: origin }, body });

test('client_secret 은 서명이 맞는 ES256 JWT', async () => {
  const jwt = await clientSecret(env, 1_700_000_000_000);
  const [h, p, s] = jwt.split('.');
  const dec = (x) => JSON.parse(Buffer.from(x, 'base64url').toString());
  assert.deepEqual(dec(h), { alg: 'ES256', kid: 'KID' });
  assert.equal(dec(p).sub, 'com.dokhaehanip.app'); assert.equal(dec(p).iss, 'TEAM'); assert.equal(dec(p).exp - dec(p).iat, 300);
  assert.ok(await crypto.subtle.verify({ name: 'ECDSA', hash: 'SHA-256' }, pair.publicKey, Buffer.from(s, 'base64url'), new TextEncoder().encode(h + '.' + p)));
});

test('코드로 refresh token 을 받아 철회한다', async () => {
  const calls = [];
  const r = await appleRevoke(req('{"code":"c.1-x"}'), env, async (url, init) => {
    calls.push([url, Object.fromEntries(new URLSearchParams(init.body))]);
    return new Response(url.endsWith('/token') ? JSON.stringify({ refresh_token: 'rt' }) : '', { status: 200 });
  });
  assert.equal(r.status, 204);
  assert.equal(calls[0][1].code, 'c.1-x'); assert.equal(calls[1][1].token, 'rt'); assert.equal(calls[1][1].token_type_hint, 'refresh_token');
});

test('다른 출처, 틀린 값, 비밀값 없음, Apple 실패', async () => {
  const no = async () => { throw new Error('should not call'); };
  assert.equal((await appleRevoke(req('{"code":"a"}', 'https://dokhaehanip.com'), env, no)).status, 403);
  assert.equal((await appleRevoke(req('{"code":"a b"}'), env, no)).status, 400);
  assert.equal((await appleRevoke(req('{"code":"a"}'), {}, no)).status, 500);
  assert.equal((await appleRevoke(req('{"code":"a"}'), env, async () => new Response('', { status: 400 }))).status, 502);
});

const APP = 'capacitor://localhost';
const ACAO = 'Access-Control-Allow-Origin';
const spy = () => { const f = async () => { f.n++; throw new Error('should not call'); }; f.n = 0; return f; };
const tokenOk = (rt = 'rt') => async (url) => new Response(url.endsWith('/token') ? JSON.stringify({ refresh_token: rt }) : '', { status: 200 });
const urlsOf = (calls, impl) => async (url, init) => { calls.push(url); return impl(url, init); };

test('GET 은 405, 출처 머리말 없음, fetch 안 부름', async () => {
  const f = spy();
  const r = await appleRevoke(req(undefined, APP, 'GET'), env, f);
  assert.equal(r.status, 405); assert.equal(r.headers.get(ACAO), null); assert.equal(f.n, 0);
});

test('Origin 머리말이 없으면 403', async () => {
  const f = spy();
  const r = await appleRevoke(new Request('https://api.dokhaehanip.com/apple/revoke', { method: 'POST', body: '{"code":"a"}' }), env, f);
  assert.equal(r.status, 403); assert.equal(r.headers.get(ACAO), null); assert.equal(f.n, 0);
});

test('횟수 제한 초과는 429 이고 key 는 IP 기준', async () => {
  const keys = [];
  const e = { ...env, APP_LIMIT: { limit: async ({ key }) => { keys.push(key); return { success: false }; } } };
  const f = spy();
  const withIp = new Request('https://api.dokhaehanip.com/apple/revoke', { method: 'POST', headers: { Origin: APP, 'CF-Connecting-IP': '1.2.3.4' }, body: '{"code":"a"}' });
  const r1 = await appleRevoke(withIp, e, f);
  const r2 = await appleRevoke(req('{"code":"a"}'), e, f);
  for (const r of [r1, r2]) { assert.equal(r.status, 429); assert.equal(r.headers.get(ACAO), APP); }
  assert.deepEqual(keys, ['apple:1.2.3.4', 'apple:none']); assert.equal(f.n, 0);
});

test('본문이 틀리면 400 이고 fetch 안 부름', async () => {
  for (const body of ['nope', '{"code":1}', '{}', '{"code":""}', JSON.stringify({ code: 'a'.repeat(1025) })]) {
    const f = spy();
    const r = await appleRevoke(req(body), env, f);
    assert.equal(r.status, 400, body.slice(0, 30)); assert.equal(f.n, 0);
  }
});

test('본문이 2048자를 넘으면 400', async () => {
  const body = '{"code":"a","pad":"' + 'x'.repeat(2030) + '"}';
  assert.ok(body.length > 2048);
  const f = spy();
  assert.equal((await appleRevoke(req(body), env, f)).status, 400); assert.equal(f.n, 0);
});

test('비밀값이 하나라도 빠지면 500', async () => {
  for (const k of ['APPLE_TEAM_ID', 'APPLE_KEY_ID', 'APPLE_PRIVATE_KEY']) {
    const e = { ...env }; delete e[k];
    const f = spy();
    const r = await appleRevoke(req('{"code":"a"}'), e, f);
    assert.equal(r.status, 500, k); assert.equal(r.headers.get('Cache-Control'), 'no-store'); assert.equal(f.n, 0);
  }
});

test('refresh_token 이 없거나 잘못되면 502 이고 철회 안 부름', async () => {
  for (const tok of [undefined, '', 5]) {
    const calls = [];
    const impl = async () => new Response(tok === undefined ? '{}' : JSON.stringify({ refresh_token: tok }), { status: 200 });
    const r = await appleRevoke(req('{"code":"a"}'), env, urlsOf(calls, impl));
    assert.equal(r.status, 502, String(tok));
    assert.deepEqual(calls, ['https://appleid.apple.com/auth/token']);
  }
});

test('철회가 실패하면 502', async () => {
  const r = await appleRevoke(req('{"code":"a"}'), env, async (url) => url.endsWith('/token') ? new Response('{"refresh_token":"rt"}', { status: 200 }) : new Response('', { status: 400 }));
  assert.equal(r.status, 502);
});

test('fetch 가 던지면 502', async () => {
  const r = await appleRevoke(req('{"code":"a"}'), env, async () => { throw new Error('net'); });
  assert.equal(r.status, 502);
});

test('토큰 응답이 JSON 이 아니면 502', async () => {
  const r = await appleRevoke(req('{"code":"a"}'), env, async () => new Response('not json', { status: 200 }));
  assert.equal(r.status, 502);
});

test('개인 키가 깨졌으면 502 이고 fetch 안 부름', async () => {
  const f = spy();
  const r = await appleRevoke(req('{"code":"a"}'), { ...env, APPLE_PRIVATE_KEY: 'garbage' }, f);
  assert.equal(r.status, 502); assert.equal(f.n, 0);
});

test('성공 경로의 토큰 요청 모양과 호출 주소', async () => {
  const calls = []; const inits = [];
  const r = await appleRevoke(req('{"code":"c.1-x"}'), env, async (url, init) => { calls.push(url); inits.push(init); return tokenOk()(url); });
  assert.equal(r.status, 204);
  assert.deepEqual(calls, ['https://appleid.apple.com/auth/token', 'https://appleid.apple.com/auth/revoke']);
  const form = Object.fromEntries(new URLSearchParams(inits[0].body));
  assert.equal(form.grant_type, 'authorization_code'); assert.equal(form.client_id, 'com.dokhaehanip.app');
  assert.equal(form.client_secret.split('.').length, 3);
  assert.equal(inits[0].headers['Content-Type'], 'application/x-www-form-urlencoded');
});

test('모든 응답에 Cache-Control: no-store', async () => {
  const code = req('{"code":"a"}');
  const rs = [
    await appleRevoke(req('{"code":"a b"}'), env, spy()),
    await appleRevoke(code, { ...env, APP_LIMIT: { limit: async () => ({ success: false }) } }, spy()),
    await appleRevoke(req('{"code":"a"}'), {}, spy()),
    await appleRevoke(req('{"code":"a"}'), env, async () => new Response('', { status: 400 })),
    await appleRevoke(req('{"code":"a"}'), env, tokenOk()),
  ];
  assert.deepEqual(rs.map((r) => r.status), [400, 429, 500, 502, 204]);
  for (const r of rs) assert.equal(r.headers.get('Cache-Control'), 'no-store');
});
