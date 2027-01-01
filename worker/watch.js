// 사이트 감시와 Slack 알림(Cloudflare cron). GitHub 예약 실행은 몇 시간씩 늦게 돌 때가 있어서
// (2026-11-18 catchup 이 5시간 늦음) 감시는 여기서 한다. 발행 워크플로 실패 알림은 .github/workflows/notify.yml 이 한다.
// - 5분마다: 첫 화면과 latest.json 이 열리는지. 두 번 연속 실패하면 "안 열림", 다시 열리면 "복구"를 한 번씩 보낸다.
// - 매일 08:40 KST: 오늘 지문이 언어마다 latest.json 에 올라왔는지. 빠진 언어가 있으면 보낸다.
// 상태는 KV(ALERTS)에 둔다. 비밀값: npx wrangler secret put SLACK_WEBHOOK_URL (없으면 아무것도 보내지 않는다)
import { sha256hex } from './track.js';
const SITE = 'https://dokhaehanip.com';
const ACTIONS = 'https://github.com/chrisjo-dev/english-reading/actions';
export const DAILY = { en: '영어', ja: '일본어', de: '독일어' };
export const CRON_PUBLISHED = '40 23 * * *'; // 08:40 KST
const FAILS_TO_ALERT = 2;
export const ALERT_TRIES = 3; // 장애 알림이 거절되면 다음 정기 점검에서 다시 보낸다. 처음 한 번을 더해 모두 이만큼

// 전달 결과: 'sent' 받음, 'rejected' Slack 이 응답으로 거절(429 등), 'unknown' 응답을 못 받음(전달됐을 수도 있다), 'off' 웹훅 없음
export async function post(env, text, fetchImpl = fetch) {
  if (!env.SLACK_WEBHOOK_URL) return 'off';
  let r;
  try {
    r = await fetchImpl(env.SLACK_WEBHOOK_URL, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }),
    });
  } catch (e) {
    return 'unknown';
  }
  return r.ok ? 'sent' : 'rejected';
}

export async function slack(env, text, fetchImpl = fetch) {
  return (await post(env, text, fetchImpl)) === 'sent';
}

function get(url, fetchImpl) {
  return fetchImpl(url, { redirect: 'follow', signal: AbortSignal.timeout(15000), headers: { 'Cache-Control': 'no-cache' } });
}

// 실패 이유를 돌려준다. 정상이면 빈 문자열
export async function probe(fetchImpl = fetch, now = Date.now()) {
  try {
    const home = await get(SITE + '/?watch=' + now, fetchImpl);
    if (!home.ok) return `첫 화면 HTTP ${home.status}`;
    if (!(await home.text()).includes('독해한입')) return '첫 화면 내용이 비어 있음';
    const latest = await get(SITE + '/latest.json?watch=' + now, fetchImpl);
    if (!latest.ok) return `latest.json HTTP ${latest.status}`;
    await latest.json();
    return '';
  } catch (e) {
    return '연결 실패(' + ((e && e.name) || 'error') + ')';
  }
}

export async function checkUp(env, fetchImpl = fetch, now = Date.now()) {
  const why = await probe(fetchImpl, now);
  let prev = { fails: 0, down: false };
  try { prev = { ...prev, ...JSON.parse((await env.ALERTS.get('up')) || '{}') }; } catch (e) {}
  // down 은 장애 감지, alert 는 장애 알림 전달 결과. 거절됐을 때만 tries 가 ALERT_TRIES 에 닿을 때까지 다시 보낸다
  let next;
  if (why) {
    next = { ...prev, fails: prev.fails + 1, why };
    const first = !prev.down && next.fails >= FAILS_TO_ALERT;
    const retry = prev.down && prev.alert === 'rejected' && (prev.tries || 0) < ALERT_TRIES;
    if (first) {
      next.down = true;
      next.since = now;
    }
    if (first || retry) {
      next.alert = await post(env, `🔴 독해한입 사이트가 열리지 않아요: ${why}. 5분마다 다시 확인하고 열리면 알려 드릴게요. ${SITE}/`, fetchImpl);
      next.tries = (first ? 0 : prev.tries || 0) + 1;
    }
  } else {
    // 장애 알림이 끝내 거절됐으면 복구 알림만 따로 보내지 않는다. 응답을 못 받은 경우는 전달됐을 수 있어 보낸다
    if (prev.down && prev.alert !== 'rejected') {
      const min = Math.max(1, Math.round((now - (prev.since || now)) / 60000));
      await slack(env, `🟢 독해한입 사이트가 다시 열려요. 약 ${min}분 동안 열리지 않았어요(${prev.why || '이유 모름'}).`, fetchImpl);
    }
    next = { fails: 0, down: false };
  }
  if (JSON.stringify(next) !== JSON.stringify(prev)) await env.ALERTS.put('up', JSON.stringify(next));
  return next;
}

export function kstDate(now) {
  return new Date(now + 9 * 3600 * 1000).toISOString().slice(0, 10);
}

export async function checkPublished(env, fetchImpl = fetch, now = Date.now()) {
  const today = kstDate(now);
  let langs = null;
  try {
    const r = await get(SITE + '/latest.json?watch=' + now, fetchImpl);
    if (r.ok) langs = (await r.json()).langs || {};
  } catch (e) {}
  if (!langs) {
    await slack(env, `🟠 오늘(${today}) 발행 확인 실패: latest.json 을 읽지 못했어요. ${ACTIONS}`, fetchImpl);
    return ['?'];
  }
  const missing = Object.keys(DAILY).filter((l) => !(langs[l] && langs[l].latest === today));
  if (missing.length) {
    await env.ALERTS.put('late:' + today, '1', { expirationTtl: 2 * 864e5 });
    const list = missing.map((l) => `${DAILY[l]}(마지막 ${(langs[l] && langs[l].latest) || '없음'})`).join(', ');
    await slack(env, `🟠 오늘(${today}) 지문이 아직 안 올라온 언어: ${list}. 발행 기록: ${ACTIONS}`, fetchImpl);
  }
  return missing;
}

// 행동 기록 알림(계획 docs/funnel-analytics-plan.md 11절): 매시 정각에 지난 한 시간을 본다. 같은 알림은 6시간에 한 번(ALERTS KV)
export const CRON_HOURLY = '0 * * * *';
const SB = 'https://kfprgssvigujxphfmlth.supabase.co/rest/v1/';
const ADMIN = SITE + '/admin/';

async function rpc(env, name, args, fetchImpl) {
  const key = env.SUPABASE_SERVICE_ROLE_KEY;
  const h = { apikey: key, 'Content-Type': 'application/json' };
  if (!key.startsWith('sb_')) h.Authorization = `Bearer ${key}`;
  const r = await fetchImpl(SB + 'rpc/' + name, { method: 'POST', headers: h, body: JSON.stringify(args) });
  if (!r.ok) throw new Error(name + ' ' + r.status);
  return r.json();
}

// 방문자가 보낸 글(오류 문구)은 Slack 서식이 먹지 않게 바꾸고 짧게 자른다. 원문은 운영 화면에서 본다
const slackSafe = (s) => String(s).slice(0, 80).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

// 한 알림의 실패(KV, Slack)가 다른 판정을 막지 않게 한다
async function once(env, key, text, fetchImpl) {
  try { return await once1(env, key, text, fetchImpl); } catch (e) { console.error('alert failed', key.slice(0, 40), e); return false; }
}
async function once1(env, key, text, fetchImpl) {
  if (await env.ALERTS.get('a:' + key)) return false;
  await env.ALERTS.put('a:' + key, '1', { expirationTtl: 6 * 3600 });
  await slack(env, text, fetchImpl);
  const k = env.SUPABASE_SERVICE_ROLE_KEY, h = { apikey: k, 'Content-Type': 'application/json', Prefer: 'return=minimal' };
  if (!k.startsWith('sb_')) h.Authorization = `Bearer ${k}`;
  await fetchImpl(SB + 'dkh_note', { method: 'POST', headers: h, body: JSON.stringify({ kind: 'alert', text: text.slice(0, 300) }) }).catch(() => null);
  return true;
}

// 알림 판정. 보낸 알림 열쇠 목록을 돌려준다(시험용)
export async function checkTrack(env, fetchImpl = fetch, now = Date.now()) {
  if (!env.SUPABASE_SERVICE_ROLE_KEY) return [];
  const hour = new Date(Math.floor(now / 3600e3) * 3600e3 - 3600e3);  // 지난 한 시간의 시작
  const kh = (hour.getUTCHours() + 9) % 24;
  const sent = [];
  const s = await rpc(env, 'dkh_alert_stats', { p_hour: hour.toISOString() }, fetchImpl);
  // 1) 처음 본 오류를 한 시간에 3명 이상
  for (const e of s.new_errors || []) {
    // KV 키 상한(512바이트)을 넘지 않게 오류 묶음은 해시로
    if (await once(env, 'new:' + (await sha256hex(String(e.s))).slice(0, 32), `🟠 새 오류를 ${Number(e.n)}명이 겪었어요: ${slackSafe(e.s)}. ${ADMIN}#A08`, fetchImpl)) sent.push('new');
  }
  // 2) 오류 겪은 비율이 지난주 같은 시간의 2배(사람이 20명 넘을 때)
  const rate = s.people ? s.err_people / s.people : 0, before = s.people_week ? s.err_people_week / s.people_week : 0;
  if (s.people >= 20 && s.err_people >= 3 && rate >= 2 * Math.max(before, 0.01)) {
    if (await once(env, 'errrate', `🟠 오류를 겪은 사람 비율이 ${Math.round(rate * 100)}%예요(지난주 같은 시간 ${Math.round(before * 100)}%). ${ADMIN}#A08`, fetchImpl)) sent.push('errrate');
  }
  // 4) 8~23시 한 시간 줄 수가 지난주 같은 시간의 70% 미만. 7시 따로 보기는 아침 메일을 끝내며 뺐다(2026-12)
  const drop = (x) => x.rows_week >= 50 && x.rows < 0.7 * x.rows_week;
  if (kh >= 8 && kh <= 23 && drop(s)) {
    if (await once(env, 'rows', `🔴 행동 기록이 줄었어요: ${kh}시 ${s.rows}줄(지난주 같은 시간 ${s.rows_week}줄). 수집 스크립트나 Worker /track 을 봐 주세요.`, fetchImpl)) sent.push('rows');
  }
  // 3) 퍼널 한 단계 비율이 7일 평균보다 30% 넘게 떨어짐(그날 방문 100 이상). 한국 시간 9시에 어제 하루를 본다
  if (kh === 9) {
    const day = kstDate(hour.getTime() - 864e5);  // 어제(한국 날짜)
    for (const kind of ['web', 'app']) {
      const rows = await rpc(env, 'dkh_alert_funnel', { p_kind: kind, p_day: day }, fetchImpl);
      for (const m of funnelDrops(rows, day)) {
        if (await once(env, `funnel:${kind}:${m.step}`, `🟠 ${kind === 'web' ? '웹' : '앱'} 퍼널 ${m.step - 1}→${m.step}단계가 어제 ${m.today}%(7일 평균 ${m.avg}%)로 떨어졌어요. ${ADMIN}`, fetchImpl)) sent.push('funnel');
      }
    }
  }
  return sent;
}

// [{d, step, n}] 에서 그날 단계 비율이 앞 7일 평균의 70% 미만인 단계
export function funnelDrops(rows, day) {
  const by = {};
  for (const r of rows) (by[r.d] = by[r.d] || {})[r.step] = r.n;
  const t = by[day] || {};
  if (!(t[1] >= 100)) return [];
  const out = [];
  for (let step = 2; step <= 7; step++) {
    if (!t[step - 1]) continue;
    const today = t[step] / t[step - 1] || 0;
    const past = Object.keys(by).filter((d) => d < day).map((d) => by[d][step - 1] ? (by[d][step] || 0) / by[d][step - 1] : null).filter((x) => x !== null);
    if (past.length < 3) continue;
    const avg = past.reduce((a, b) => a + b, 0) / past.length;
    if (avg > 0 && today < 0.7 * avg) out.push({ step, today: Math.round(today * 100), avg: Math.round(avg * 100) });
  }
  return out;
}

export async function scheduled(event, env) {
  if (event.cron === CRON_PUBLISHED) await checkPublished(env);
  else if (event.cron === CRON_HOURLY) await checkTrack(env);
  else await checkUp(env);
}
