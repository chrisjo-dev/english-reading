// node --test worker/watch.test.mjs : 사이트 감시와 Slack 알림(watch.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import { checkUp, checkPublished, kstDate, CRON_PUBLISHED, scheduled, probe, slack } from './watch.js';

const HOOK = 'https://hooks.slack.example/T/B/x';
function kv() {
  const m = new Map();
  return { get: async (k) => (m.has(k) ? m.get(k) : null), put: async (k, v) => { m.set(k, v); }, m };
}
// site: { home: 200|500|'throw', latest: {...} | 500 }
function fakeFetch(site, sent) {
  return async (url, opts = {}) => {
    if (url === HOOK) { sent.push(JSON.parse(opts.body).text); return new Response('ok'); }
    if (url.startsWith('https://dokhaehanip.com/?')) {
      if (site.home === 'throw') throw Object.assign(new Error('timeout'), { name: 'TimeoutError' });
      return new Response(site.home === 200 ? '<title>독해한입</title>' : 'err', { status: site.home });
    }
    if (url.startsWith('https://dokhaehanip.com/latest.json?')) {
      return typeof site.latest === 'number' ? new Response('x', { status: site.latest }) : new Response(JSON.stringify(site.latest));
    }
    throw new Error('unexpected ' + url);
  };
}
const T0 = Date.UTC(2026, 10, 18, 3, 0); // 2026-11-18 12:00 KST

test('한 번 실패는 알리지 않고, 두 번 연속이면 한 번만, 복구도 한 번만 알린다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, sent = [];
  const site = { home: 500, latest: { langs: {} } };
  await checkUp(env, fakeFetch(site, sent), T0);
  assert.equal(sent.length, 0);
  await checkUp(env, fakeFetch(site, sent), T0 + 5 * 60000);
  assert.equal(sent.length, 1);
  assert.match(sent[0], /열리지 않아요: 첫 화면 HTTP 500/);
  await checkUp(env, fakeFetch(site, sent), T0 + 10 * 60000);
  assert.equal(sent.length, 1); // 계속 다운이어도 다시 보내지 않는다
  site.home = 200;
  await checkUp(env, fakeFetch(site, sent), T0 + 20 * 60000);
  assert.equal(sent.length, 2);
  assert.match(sent[1], /다시 열려요\. 약 15분/);
  await checkUp(env, fakeFetch(site, sent), T0 + 25 * 60000);
  assert.equal(sent.length, 2);
});

test('중간에 한 번 살아나면 연속 실패 수를 다시 센다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, sent = [];
  const site = { home: 'throw', latest: { langs: {} } };
  await checkUp(env, fakeFetch(site, sent), T0);
  site.home = 200;
  await checkUp(env, fakeFetch(site, sent), T0 + 1);
  site.home = 'throw';
  await checkUp(env, fakeFetch(site, sent), T0 + 2);
  assert.equal(sent.length, 0);
  await checkUp(env, fakeFetch(site, sent), T0 + 3);
  assert.match(sent[0], /연결 실패\(TimeoutError\)/);
});

test('정상일 때는 KV 에 쓰지 않는다(무료 쓰기 한도)', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, sent = [];
  let puts = 0; const put = env.ALERTS.put; env.ALERTS.put = async (k, v) => { puts++; return put(k, v); };
  for (let i = 0; i < 3; i++) await checkUp(env, fakeFetch({ home: 200, latest: { langs: {} } }, sent), T0 + i);
  assert.equal(puts, 0);
  assert.equal(sent.length, 0);
});

test('오늘 지문 확인: 빠진 언어만 알린다', async () => {
  const sent = [], env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() };
  const today = kstDate(T0);
  assert.equal(today, '2026-11-18');
  const all = { langs: { en: { latest: today }, ja: { latest: today }, de: { latest: today } } };
  assert.deepEqual(await checkPublished(env, fakeFetch({ home: 200, latest: all }, sent), T0), []);
  assert.equal(sent.length, 0);
  const some = { langs: { en: { latest: today }, ja: { latest: '2026-11-17' } } };
  assert.deepEqual(await checkPublished(env, fakeFetch({ home: 200, latest: some }, sent), T0), ['ja', 'de']);
  assert.match(sent[0], /일본어\(마지막 2026-11-17\), 독일어\(마지막 없음\)/);
  await checkPublished(env, fakeFetch({ home: 200, latest: 503 }, sent), T0);
  assert.match(sent[1], /latest\.json 을 읽지 못했어요/);
});

test('KST 날짜는 자정 경계에서 바뀐다', () => {
  assert.equal(kstDate(Date.UTC(2026, 10, 17, 14, 59)), '2026-11-17');
  assert.equal(kstDate(Date.UTC(2026, 10, 17, 15, 0)), '2026-11-18');
});

test('웹훅이 없으면 아무것도 보내지 않고, cron 에 따라 할 일을 고른다', async () => {
  const env = { ALERTS: kv() };
  const orig = globalThis.fetch, urls = [];
  globalThis.fetch = async (url) => { urls.push(url); return new Response('err', { status: 500 }); };
  try {
    await scheduled({ cron: '*/5 * * * *' }, env);
    await scheduled({ cron: '*/5 * * * *' }, env);
    await scheduled({ cron: CRON_PUBLISHED }, env);
  } finally { globalThis.fetch = orig; }
  assert.ok(urls.every((u) => u.startsWith('https://dokhaehanip.com/')));
  assert.equal(urls.filter((u) => u.includes('latest.json')).length, 1); // 5분 점검 두 번은 첫 화면에서 멈춤, 08:40 점검 한 번
  assert.equal(JSON.parse(env.ALERTS.m.get('up')).down, true);
});

// ---- 보강: probe / slack / checkUp / checkPublished ----
const HOME_OK = () => new Response('<title>독해한입</title>');

test('probe: 첫 화면이 200이어도 본문에 독해한입이 없으면 비어 있다고 한다', async () => {
  const f = async () => new Response('<html></html>');
  assert.equal(await probe(f, T0), '첫 화면 내용이 비어 있음');
});

test('probe: latest.json 이 500이면 상태 코드를 적는다', async () => {
  assert.equal(await probe(fakeFetch({ home: 200, latest: 500 }, []), T0), 'latest.json HTTP 500');
});

test('probe: latest.json 이 JSON 이 아니면 SyntaxError 로 연결 실패', async () => {
  const f = async (url) => (url.includes('/latest.json') ? new Response('<html>not json') : HOME_OK());
  assert.equal(await probe(f, T0), '연결 실패(SyntaxError)');
});

test('probe: 정상이면 빈 문자열이고, 부른 주소와 옵션이 맞다', async () => {
  const calls = [];
  const f = async (url, opts) => {
    calls.push({ url, opts });
    return url.includes('/latest.json') ? new Response('{}') : HOME_OK();
  };
  assert.equal(await probe(f, T0), '');
  assert.deepEqual(calls.map((c) => c.url), [
    `https://dokhaehanip.com/?watch=${T0}`,
    `https://dokhaehanip.com/latest.json?watch=${T0}`,
  ]);
  for (const c of calls) {
    assert.equal(c.opts.redirect, 'follow');
    assert.equal(c.opts.headers['Cache-Control'], 'no-cache');
  }
});

test('probe: 이름 없는 값을 던지면 연결 실패(error)', async () => {
  const f = async () => { throw {}; };
  assert.equal(await probe(f, T0), '연결 실패(error)');
});

test('slack: 웹훅이 없으면 false 이고 fetch 를 부르지 않는다', async () => {
  let called = 0;
  assert.equal(await slack({}, '안녕', async () => { called++; return new Response('ok'); }), false);
  assert.equal(called, 0);
});

test('slack: 응답에 따라 true/false, fetch 가 던져도 false, 본문과 머리말이 맞다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK };
  const seen = [];
  const mk = (status) => async (url, opts) => { seen.push({ url, opts }); return new Response('x', { status }); };
  assert.equal(await slack(env, '글 하나', mk(200)), true);
  assert.equal(await slack(env, '글 둘', mk(500)), false);
  assert.equal(await slack(env, '글 셋', async () => { throw new Error('boom'); }), false);
  assert.equal(seen[0].url, HOOK);
  assert.equal(seen[0].opts.method, 'POST');
  assert.equal(seen[0].opts.headers['Content-Type'], 'application/json');
  assert.equal(seen[0].opts.body, JSON.stringify({ text: '글 하나' }));
  assert.deepEqual(JSON.parse(seen[1].opts.body), { text: '글 둘' });
});

test('checkUp: Slack 이 500이어도 던지지 않고 down 이 저장된다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() };
  const base = fakeFetch({ home: 500, latest: { langs: {} } }, []);
  const f = async (url, opts) => (url === HOOK ? new Response('no', { status: 500 }) : base(url, opts));
  await checkUp(env, f, T0);
  await checkUp(env, f, T0 + 1);
  assert.equal(JSON.parse(env.ALERTS.m.get('up')).down, true);
});

test('checkUp: KV 의 up 이 깨진 JSON 이어도 처음 상태로 본다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, sent = [];
  env.ALERTS.m.set('up', 'not json');
  const r = await checkUp(env, fakeFetch({ home: 500, latest: { langs: {} } }, sent), T0);
  assert.equal(r.fails, 1);
  assert.equal(r.down, false);
  assert.equal(sent.length, 0);
});

test('checkUp: 첫 실패에 fails 와 why 가, 두 번째 실패에 since 가 저장된다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, sent = [];
  const site = { home: 500, latest: { langs: {} } };
  await checkUp(env, fakeFetch(site, sent), T0);
  const first = JSON.parse(env.ALERTS.m.get('up'));
  assert.equal(first.fails, 1);
  assert.equal(first.why, '첫 화면 HTTP 500');
  await checkUp(env, fakeFetch(site, sent), T0 + 5 * 60000);
  assert.equal(JSON.parse(env.ALERTS.m.get('up')).since, T0 + 5 * 60000);
});

test('checkUp: since 와 why 가 없는 down 상태에서 살아나면 이유 모름으로 알린다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, sent = [];
  env.ALERTS.m.set('up', '{"down":true,"fails":2}');
  await checkUp(env, fakeFetch({ home: 200, latest: { langs: {} } }, sent), T0);
  assert.equal(sent.length, 1);
  assert.match(sent[0], /약 1분 동안 열리지 않았어요\(이유 모름\)/);
  assert.deepEqual(JSON.parse(env.ALERTS.m.get('up')), { fails: 0, down: false });
});

test('checkUp: 돌려주는 값이 저장한 상태와 같다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, sent = [];
  assert.deepEqual(await checkUp(env, fakeFetch({ home: 200, latest: { langs: {} } }, sent), T0), { fails: 0, down: false });
  const r = await checkUp(env, fakeFetch({ home: 500, latest: { langs: {} } }, sent), T0 + 1);
  assert.deepEqual(r, JSON.parse(env.ALERTS.m.get('up')));
});

test('checkPublished: fetch 가 던지면 ["?"] 와 읽지 못했다는 알림', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, sent = [];
  const f = async (url, opts) => {
    if (url === HOOK) { sent.push(JSON.parse(opts.body).text); return new Response('ok'); }
    throw new Error('down');
  };
  assert.deepEqual(await checkPublished(env, f, T0), ['?']);
  assert.equal(sent.length, 1);
  assert.match(sent[0], /latest\.json 을 읽지 못했어요/);
});

test('checkPublished: langs 가 없으면 세 언어 모두 빠진 것으로 본다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, sent = [];
  assert.deepEqual(await checkPublished(env, fakeFetch({ home: 200, latest: {} }, sent), T0), ['en', 'ja', 'de']);
  assert.match(sent[0], /영어\(마지막 없음\)/);
});

test('checkPublished: 알림 글에 KST 날짜와 actions 주소가 들어 있다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, sent = [];
  await checkPublished(env, fakeFetch({ home: 200, latest: { langs: {} } }, sent), T0);
  assert.match(sent[0], /2026-11-18/);
  assert.ok(sent[0].includes('https://github.com/chrisjo-dev/english-reading/actions'));
});
