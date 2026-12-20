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
