// node --test worker/  (의존 없음)
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './index.js';
import { kakaoToken, kakaoApp, APP_BACK } from './kakao.js';

const SITE = 'https://dokhaehanip.com';
const env = { KAKAO_REST_API_KEY: 'k', KAKAO_CLIENT_SECRET: 's' };
const req = (method, body, origin = SITE) => new Request('https://api.dokhaehanip.com/kakao/token', {
  method, headers: { Origin: origin, 'Content-Type': 'application/json' }, body,
});

test('preflight는 사이트 주소에만 열린다', async () => {
  const r = await kakaoToken(req('OPTIONS'), env);
  assert.equal(r.status, 204);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), SITE);
  const bad = await kakaoToken(req('OPTIONS', undefined, 'https://evil.example'), env);
  assert.equal(bad.status, 403);
  assert.equal(bad.headers.get('Access-Control-Allow-Origin'), null);
});

test('다른 출처의 POST는 거부하고 카카오를 부르지 않는다', async () => {
  let called = false;
  const r = await kakaoToken(req('POST', '{"code":"abc"}', 'https://evil.example'), env, async () => { called = true; });
  assert.equal(r.status, 403);
  assert.equal(called, false);
});

test('비밀값이 없으면 not_configured', async () => {
  const r = await kakaoToken(req('POST', '{"code":"abc"}'), {});
  assert.equal(r.status, 500);
});

test('잘못된 code는 400', async () => {
  for (const b of ['nope', '{"code":"a b"}', '{"code":1}', JSON.stringify({ code: 'x'.repeat(3000) })]) {
    const r = await kakaoToken(req('POST', b), env, async () => { throw new Error('should not call'); });
    assert.equal(r.status, 400, b.slice(0, 20));
  }
});

test('성공하면 id_token만 돌려주고 redirect_uri는 사이트 콜백이다', async () => {
  let sent;
  const r = await kakaoToken(req('POST', '{"code":"abc_DEF-1"}'), env, async (url, init) => {
    sent = Object.fromEntries(new URLSearchParams(init.body));
    return new Response(JSON.stringify({ id_token: 'idt', access_token: 'at', refresh_token: 'rt' }));
  });
  assert.equal(r.status, 200);
  assert.deepEqual(await r.json(), { id_token: 'idt' });
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), SITE);
  assert.equal(sent.redirect_uri, SITE + '/join/callback/');
  assert.equal(sent.client_secret, 's');
});

test('카카오가 실패하거나 id_token이 없으면 400', async () => {
  const a = await kakaoToken(req('POST', '{"code":"abc"}'), env, async () => new Response('x', { status: 401 }));
  const b = await kakaoToken(req('POST', '{"code":"abc"}'), env, async () => new Response('{"access_token":"at"}'));
  assert.equal(a.status, 400);
  assert.equal(b.status, 400);
});

test('다른 경로는 404', async () => {
  const r = await worker.fetch(new Request('https://api.dokhaehanip.com/x'), env);
  assert.equal(r.status, 404);
});

test('앱 카카오: 코드를 id_token 으로 바꿔 앱 주소로 돌려보낸다', async () => {
  const st = 'a'.repeat(32);
  let sent;
  const r = await kakaoApp(new Request(`${APP_BACK}?code=abc&state=${st}`), env, async (url, init) => { sent = init.body; return new Response(JSON.stringify({ id_token: 'tok' })); });
  assert.equal(r.status, 302);
  const loc = new URL(r.headers.get('Location'));
  assert.equal(loc.protocol, 'dokhaehanip:');
  assert.equal(loc.searchParams.get('id_token'), 'tok');
  assert.equal(loc.searchParams.get('state'), st);
  assert.equal(new URLSearchParams(sent).get('redirect_uri'), APP_BACK);
});

test('앱 카카오: 틀린 state 는 400, 취소와 실패는 앱에 알린다', async () => {
  const st = 'b'.repeat(32), no = async () => { throw new Error('should not call'); };
  assert.equal((await kakaoApp(new Request(`${APP_BACK}?code=abc&state=xyz`), env, no)).status, 400);
  const c = new URL((await kakaoApp(new Request(`${APP_BACK}?error=access_denied&state=${st}`), env, no)).headers.get('Location'));
  assert.equal(c.searchParams.get('error'), 'canceled');
  const f = new URL((await kakaoApp(new Request(`${APP_BACK}?code=abc&state=${st}`), env, async () => new Response('', { status: 400 }))).headers.get('Location'));
  assert.equal(f.searchParams.get('error'), 'failed'); assert.equal(f.searchParams.get('id_token'), null);
  assert.equal((await kakaoApp(new Request(`${APP_BACK}?code=abc&state=${st}`, { method: 'POST' }), env, no)).status, 405);
});

// ---- 오류 응답 보강 ----
const counter = (res) => {
  const f = async (url, init) => { f.calls++; f.last = { url, init }; return res ? res() : new Response(JSON.stringify({ id_token: 'idt' })); };
  f.calls = 0;
  return f;
};
const EVIL = 'https://evil.example';
const post = (body, e = env, fetchImpl = counter(), origin = SITE) => kakaoToken(req('POST', body, origin), e, fetchImpl);

test('토큰: 오류 본문 이름', async () => {
  const f1 = counter();
  const a = await post('{"code":"abc"}', env, f1, EVIL);
  assert.equal(a.status, 403); assert.deepEqual(await a.json(), { error: 'forbidden' }); assert.equal(f1.calls, 0);
  const f2 = counter();
  const b = await post('{"code":"abc"}', {}, f2);
  assert.deepEqual(await b.json(), { error: 'not_configured' }); assert.equal(f2.calls, 0);
  const f3 = counter();
  const c = await post('{"code":"a b"}', env, f3);
  assert.deepEqual(await c.json(), { error: 'bad_request' }); assert.equal(f3.calls, 0);
  const d = await post('{"code":"abc"}', env, counter(() => new Response('x', { status: 401 })));
  assert.deepEqual(await d.json(), { error: 'exchange_failed' });
  const e = await kakaoToken(req('GET'), env, counter());
  assert.deepEqual(await e.json(), { error: 'method_not_allowed' });
});

test('토큰: GET, PUT 은 405 이고 CORS 는 사이트 출처에만 붙는다', async () => {
  for (const m of ['GET', 'PUT']) {
    const f = counter();
    const ok = await kakaoToken(req(m), env, f);
    assert.equal(ok.status, 405, m);
    assert.equal(ok.headers.get('Access-Control-Allow-Origin'), SITE, m);
    const bad = await kakaoToken(req(m, undefined, EVIL), env, f);
    assert.equal(bad.status, 405, m);
    assert.equal(bad.headers.get('Access-Control-Allow-Origin'), null, m);
    assert.equal(f.calls, 0);
  }
});

test('토큰: 403 에는 CORS 머리말이 없고 400, 500 에는 사이트 주소로 있다', async () => {
  const r403 = await post('{"code":"abc"}', env, counter(), EVIL);
  assert.equal(r403.status, 403);
  assert.equal(r403.headers.get('Access-Control-Allow-Origin'), null);
  const r400 = await post('nope');
  assert.equal(r400.status, 400);
  assert.equal(r400.headers.get('Access-Control-Allow-Origin'), SITE);
  const r500 = await post('{"code":"abc"}', {});
  assert.equal(r500.status, 500);
  assert.equal(r500.headers.get('Access-Control-Allow-Origin'), SITE);
});

test('토큰: JSON 응답 머리말(Content-Type, no-store, Vary)', async () => {
  const rs = [
    await post('{"code":"abc"}'),
    await post('nope'),
    await post('{"code":"abc"}', {}),
    await post('{"code":"abc"}', env, counter(() => new Response('x', { status: 500 }))),
    await post('{"code":"abc"}', env, counter(), EVIL),
    await kakaoToken(req('GET'), env),
    await kakaoToken(req('OPTIONS', undefined, EVIL), env),
  ];
  for (const r of rs) {
    assert.equal(r.headers.get('Content-Type'), 'application/json');
    assert.equal(r.headers.get('Cache-Control'), 'no-store');
    if (r.headers.get('Access-Control-Allow-Origin')) assert.equal(r.headers.get('Vary'), 'Origin');
  }
  const ok = await post('{"code":"abc"}');
  assert.equal(ok.status, 200);
  assert.equal(ok.headers.get('Vary'), 'Origin');
  assert.equal(ok.headers.get('Cache-Control'), 'no-store');
});

test('토큰: 비밀값 하나만 있어도 500', async () => {
  for (const e of [{ KAKAO_REST_API_KEY: 'k' }, { KAKAO_CLIENT_SECRET: 's' }]) {
    const f = counter();
    const r = await post('{"code":"abc"}', e, f);
    assert.equal(r.status, 500);
    assert.deepEqual(await r.json(), { error: 'not_configured' });
    assert.equal(f.calls, 0);
  }
});

test('토큰: 본문이 2049자 이상이면 400, 카카오를 부르지 않는다', async () => {
  const f = counter();
  const body = JSON.stringify({ code: 'abc', pad: 'x'.repeat(2049 - '{"code":"abc","pad":""}'.length) });
  assert.equal(body.length, 2049);
  const r = await post(body, env, f);
  assert.equal(r.status, 400);
  assert.deepEqual(await r.json(), { error: 'bad_request' });
  assert.equal(f.calls, 0);
});

test('토큰: code 모양이 틀리면 400, 512자는 카카오를 부른다', async () => {
  for (const b of ['{}', '{"code":""}', '{"code":null}', JSON.stringify({ code: 'x'.repeat(513) })]) {
    const f = counter();
    const r = await post(b, env, f);
    assert.equal(r.status, 400, b.slice(0, 20));
    assert.equal(f.calls, 0, b.slice(0, 20));
  }
  const f = counter();
  const r = await post(JSON.stringify({ code: 'x'.repeat(512) }), env, f);
  assert.equal(r.status, 200);
  assert.equal(f.calls, 1);
});

test('토큰: 카카오 호출이 던지면 400 exchange_failed', async () => {
  const r = await post('{"code":"abc"}', env, async () => { throw new Error('network'); });
  assert.equal(r.status, 400);
  assert.deepEqual(await r.json(), { error: 'exchange_failed' });
});

test('토큰: 카카오 응답이 200 이어도 id_token 이 없거나 틀리면 400 exchange_failed', async () => {
  for (const text of ['not json', 'null', '{"id_token":""}', '{"id_token":1}']) {
    const r = await post('{"code":"abc"}', env, counter(() => new Response(text, { status: 200 })));
    assert.equal(r.status, 400, text);
    assert.deepEqual(await r.json(), { error: 'exchange_failed' }, text);
  }
});

test('토큰: SITE_ORIGIN 이 있으면 그 출처를 받고 원래 사이트 주소는 403', async () => {
  const local = 'http://localhost:8080';
  const e = { ...env, SITE_ORIGIN: local };
  const f = counter();
  const r = await post('{"code":"abc"}', e, f, local);
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), local);
  assert.equal(new URLSearchParams(f.last.init.body).get('redirect_uri'), local + '/join/callback/');
  const f2 = counter();
  const bad = await post('{"code":"abc"}', e, f2, SITE);
  assert.equal(bad.status, 403);
  assert.equal(f2.calls, 0);
});

test('토큰: 카카오로 보낸 요청의 주소와 값', async () => {
  const f = counter();
  await post('{"code":"abc"}', env, f);
  assert.equal(f.calls, 1);
  assert.equal(f.last.url, 'https://kauth.kakao.com/oauth/token');
  const p = new URLSearchParams(f.last.init.body);
  assert.equal(p.get('grant_type'), 'authorization_code');
  assert.equal(p.get('client_id'), env.KAKAO_REST_API_KEY);
  assert.equal(p.get('code'), 'abc');
});

test('앱 카카오: state 가 없거나, 취소인데 state 가 틀리면 400', async () => {
  const f = counter();
  assert.equal((await kakaoApp(new Request(`${APP_BACK}?code=abc`), env, f)).status, 400);
  const r = await kakaoApp(new Request(`${APP_BACK}?error=access_denied&state=xyz`), env, f);
  assert.equal(r.status, 400);
  assert.equal(r.headers.get('Location'), null);
  assert.equal(f.calls, 0);
});

test('앱 카카오: 비밀값 없음, code 없음, code 에 빈칸이면 failed 이고 카카오를 부르지 않는다', async () => {
  const st = 'c'.repeat(32);
  const cases = [
    [`${APP_BACK}?code=abc&state=${st}`, {}],
    [`${APP_BACK}?state=${st}`, env],
    [`${APP_BACK}?code=a%20b&state=${st}`, env],
  ];
  for (const [url, e] of cases) {
    const f = counter();
    const r = await kakaoApp(new Request(url), e, f);
    assert.equal(r.status, 302, url);
    const loc = new URL(r.headers.get('Location'));
    assert.equal(loc.searchParams.get('error'), 'failed', url);
    assert.equal(loc.searchParams.get('id_token'), null, url);
    assert.equal(f.calls, 0, url);
  }
});

test('앱 카카오: 카카오 호출이 던지면 failed 이고 id_token 이 없다', async () => {
  const st = 'd'.repeat(32);
  const r = await kakaoApp(new Request(`${APP_BACK}?code=abc&state=${st}`), env, async () => { throw new Error('network'); });
  assert.equal(r.status, 302);
  const loc = new URL(r.headers.get('Location'));
  assert.equal(loc.searchParams.get('error'), 'failed');
  assert.equal(loc.searchParams.get('id_token'), null);
});

test('앱 카카오: 302 응답은 모두 no-store 이고 state 를 그대로 돌려준다', async () => {
  const st = 'e'.repeat(32);
  const rs = [
    await kakaoApp(new Request(`${APP_BACK}?code=abc&state=${st}`), env, counter()),
    await kakaoApp(new Request(`${APP_BACK}?error=access_denied&state=${st}`), env, counter()),
    await kakaoApp(new Request(`${APP_BACK}?code=abc&state=${st}`), {}, counter()),
    await kakaoApp(new Request(`${APP_BACK}?code=abc&state=${st}`), env, async () => { throw new Error('x'); }),
  ];
  for (const r of rs) {
    assert.equal(r.status, 302);
    assert.equal(r.headers.get('Cache-Control'), 'no-store');
    assert.equal(new URL(r.headers.get('Location')).searchParams.get('state'), st);
  }
});
