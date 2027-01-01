// node --test worker/watch.test.mjs : 사이트 감시와 Slack 알림(watch.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import { checkUp, checkPublished, kstDate, CRON_PUBLISHED, scheduled, probe, slack, post, ALERT_TRIES } from './watch.js';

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

// ---- 장애 알림 전달 상태(#441): 5분 간격, Slack 응답을 점검마다 정한다 ----
// codes[i]: i 번째 Slack 호출의 응답. 숫자는 그 상태로 응답, 'throw' 는 응답 유실
function slackSeq(site, codes) {
  const calls = [], delivered = [];
  const base = fakeFetch(site, []);
  const f = async (url, opts) => {
    if (url !== HOOK) return base(url, opts);
    const text = JSON.parse(opts.body).text;
    const c = codes[calls.length] ?? 200;
    calls.push(text);
    if (c === 'throw') throw Object.assign(new Error('lost'), { name: 'TimeoutError' });
    if (c >= 200 && c < 300) delivered.push(text);
    return new Response('x', { status: c });
  };
  return { f, calls, delivered };
}
async function run(env, site, f, homes) {
  const states = [];
  for (let i = 0; i < homes.length; i++) {
    site.home = homes[i];
    states.push(await checkUp(env, f, T0 + i * 5 * 60000));
  }
  return states;
}
const DOWN = /열리지 않아요/, UP = /다시 열려요/;

test('checkUp: 503,503,503,200,200 에서 두 번째 점검 429, 세 번째 성공이면 장애와 복구가 한 번씩 전달된다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, site = { home: 503, latest: { langs: {} } };
  const s = slackSeq(site, [429, 200, 200]);
  const states = await run(env, site, s.f, [503, 503, 503, 200, 200]);
  assert.equal(states[0].down, false, '첫 실패에는 알리지 않는다');
  assert.equal(states[1].alert, 'rejected');
  assert.equal(states[2].alert, 'sent');
  assert.equal(s.calls.length, 3);
  assert.equal(s.delivered.length, 2);
  assert.match(s.delivered[0], DOWN);
  assert.match(s.delivered[1], UP);
  assert.match(s.delivered[1], /약 10분/, '장애 감지 시각(두 번째 점검)부터 센다');
  assert.deepEqual(states[4], { fails: 0, down: false });
});

test('checkUp: 장애 알림이 계속 거절된 채 복구하면 복구 알림만 보내지 않고, 다음 장애는 새로 감지한다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, site = { home: 503, latest: { langs: {} } };
  const s = slackSeq(site, [429, 429, 429, 429]);
  const states = await run(env, site, s.f, [503, 503, 503, 503, 503, 503, 200]);
  assert.equal(s.calls.length, 3, `거절된 알림은 ALERT_TRIES(${ALERT_TRIES})번까지만 보낸다`);
  assert.ok(s.calls.every((t) => DOWN.test(t)), '복구 알림을 단독으로 보내지 않는다');
  assert.equal(s.delivered.length, 0);
  assert.deepEqual(states[6], { fails: 0, down: false });
  // 다음 장애: 첫 실패는 조용히, 두 번째에 새로 알리고 복구도 알린다
  const s2 = slackSeq(site, [200, 200]);
  const t = T0 + 60 * 60000;
  site.home = 503; await checkUp(env, s2.f, t);
  assert.equal(s2.calls.length, 0);
  await checkUp(env, s2.f, t + 5 * 60000);
  site.home = 200; await checkUp(env, s2.f, t + 10 * 60000);
  assert.equal(s2.delivered.length, 2);
  assert.match(s2.delivered[0], DOWN);
  assert.match(s2.delivered[1], UP);
});

test('checkUp: 첫 장애 알림이 전달되면 장애가 이어져도 다시 보내지 않는다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, site = { home: 503, latest: { langs: {} } };
  const s = slackSeq(site, [200, 200, 200]);
  await run(env, site, s.f, [503, 503, 503, 503, 503, 200, 200]);
  assert.equal(s.calls.length, 2);
  assert.match(s.calls[0], DOWN);
  assert.match(s.calls[1], UP);
});

test('checkUp: 응답 유실은 거절로 보지 않아 다시 보내지 않고, 전달됐을 수 있어 복구는 알린다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK, ALERTS: kv() }, site = { home: 503, latest: { langs: {} } };
  const s = slackSeq(site, ['throw', 200, 200]);
  const states = await run(env, site, s.f, [503, 503, 503, 503, 200]);
  assert.equal(states[1].alert, 'unknown');
  assert.equal(s.calls.length, 2);
  assert.match(s.calls[0], DOWN);
  assert.match(s.calls[1], UP);
});

test('post: 받음, 거절, 결과 불명, 웹훅 없음을 가른다', async () => {
  const env = { SLACK_WEBHOOK_URL: HOOK };
  assert.equal(await post(env, 'a', async () => new Response('ok')), 'sent');
  assert.equal(await post(env, 'a', async () => new Response('x', { status: 429 })), 'rejected');
  assert.equal(await post(env, 'a', async () => { throw new Error('lost'); }), 'unknown');
  let called = 0;
  assert.equal(await post({}, 'a', async () => { called++; return new Response('ok'); }), 'off');
  assert.equal(called, 0);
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

// 행동 기록 알림(계획 11절)
import { checkTrack, funnelDrops } from './watch.js';
const kvt = () => { const m = new Map(); return { get: async (k) => m.get(k) ?? null, put: async (k, v) => { m.set(k, v); }, m }; };
const stats = (o) => ({ rows: 1000, rows_week: 1000, people: 100, err_people: 1, people_week: 100, err_people_week: 1, new_errors: [], ...o });
function trackFetch(s, funnel = []) {
  const calls = [];
  return { calls, f: async (url, init = {}) => {
    calls.push({ url, body: init.body });
    if (url.endsWith('rpc/dkh_alert_stats')) return new Response(JSON.stringify(s));
    if (url.endsWith('rpc/dkh_alert_funnel')) return new Response(JSON.stringify(funnel));
    return new Response(null, { status: 200 });
  } };
}
const ENV2 = () => TENV();
const TENV = () => ({ SUPABASE_SERVICE_ROLE_KEY: 'sb_secret_x', SLACK_WEBHOOK_URL: 'https://hooks.slack/x', ALERTS: kvt() });
const TAT = (kst) => Date.parse(`2026-12-23T${String(kst).padStart(2, '0')}:00:30+09:00`) + 3600e3;  // kst 시 한 시간이 지난 뒤

test('checkTrack: 새 오류 3명 이상이면 한 번만 알리고 바뀐 시점에도 남긴다', async () => {
  const env = TENV();
  const { f, calls } = trackFetch(stats({ new_errors: [{ s: 'boom @ /assets/drill.js:461', n: 4 }] }));
  assert.deepEqual(await checkTrack(env, f, TAT(14)), ['new']);
  assert.ok(calls.some((c) => c.url.includes('hooks.slack') && c.body.includes('drill.js:461')));
  assert.ok(calls.some((c) => c.url.endsWith('dkh_note') && JSON.parse(c.body).kind === 'alert'));
  assert.deepEqual(await checkTrack(env, f, TAT(15)), [], '6시간 안에는 다시 보내지 않는다');
});

test('checkTrack: 오류 비율 2배, 기록 끊김', async () => {
  let r = trackFetch(stats({ err_people: 9, err_people_week: 3 }));
  assert.deepEqual(await checkTrack(TENV(), r.f, TAT(14)), ['errrate']);
  r = trackFetch(stats({ rows: 600 }));
  assert.deepEqual(await checkTrack(TENV(), r.f, TAT(14)), ['rows']);
  r = trackFetch(stats({ rows: 600 }));
  assert.deepEqual(await checkTrack(TENV(), r.f, TAT(3)), [], '새벽은 견주지 않는다');
  r = trackFetch(stats({ rows: 100 }));
  assert.deepEqual(await checkTrack(ENV2(), r.f, TAT(7)), [], '7시는 판정하지 않는다');
  r = trackFetch(stats({ rows: 100 }));
  assert.deepEqual(await checkTrack(ENV2(), r.f, TAT(9)), ['rows'], '9시 판정은 9시만 본다(7시 따로 보기는 메일을 끝내며 뺐다)');
});

test('funnelDrops: 방문 100 이상인 날, 앞 7일 평균의 70% 미만인 단계만', () => {
  const rows = [];
  for (let i = 15; i <= 21; i++) rows.push({ d: `2026-12-${i}`, step: 1, n: 200 }, { d: `2026-12-${i}`, step: 2, n: 100 }, { d: `2026-12-${i}`, step: 3, n: 50 });
  rows.push({ d: '2026-12-22', step: 1, n: 200 }, { d: '2026-12-22', step: 2, n: 60 }, { d: '2026-12-22', step: 3, n: 30 });
  assert.deepEqual(funnelDrops(rows, '2026-12-22'), [{ step: 2, today: 30, avg: 50 }]);
  assert.deepEqual(funnelDrops(rows.map((r) => r.d === '2026-12-22' && r.step === 1 ? { ...r, n: 90 } : r), '2026-12-22'), [], '방문 100 미만');
});

test('checkTrack: 긴 오류 문구는 열쇠를 해시로, Slack 에는 서식이 먹지 않게, 한 알림 실패가 다른 판정을 막지 않는다', async () => {
  const env = TENV();
  const evil = '<!channel> <https://evil.example|관리자 확인>' + '가'.repeat(190);
  const { f, calls } = trackFetch(stats({ new_errors: [{ s: evil, n: 3 }], rows: 600 }));
  const put = env.ALERTS.put;
  env.ALERTS.put = async (k, v, o) => { if (Buffer.byteLength(k) > 512) throw new Error('KV key too long'); return put(k, v, o); };
  assert.deepEqual(await checkTrack(env, f, TAT(14)), ['new', 'rows']);
  const msg = calls.find((c) => c.url.includes('hooks.slack') && c.body.includes('새 오류')).body;
  assert.ok(!msg.includes('<!channel>') && msg.includes('&lt;!channel&gt;'));
  const env2 = TENV(); env2.ALERTS.get = async () => { throw new Error('kv down'); };
  assert.deepEqual(await checkTrack(env2, trackFetch(stats({ rows: 600 })).f, TAT(14)), [], 'KV 가 죽어도 던지지 않는다');
});
