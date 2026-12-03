// node --test tests/openchat.test.mjs : 첫 화면 오픈채팅 팝업의 "일주일 동안 보지 않기"(landing/src/lib/openchat.ts)
import test from 'node:test';
import assert from 'node:assert/strict';

const { shouldShow, WEEK } = await import('../landing/src/lib/openchat.ts');
const now = Date.UTC(2026, 11, 3, 3);  // 2026-12-03 12:00 KST
const day = 24 * 60 * 60 * 1000;

test('처음 온 사람에게는 뜬다', () => {
  assert.equal(shouldShow([null, null], now), true);
});

test('닫으면 7일 동안 안 뜨고, 7일이 지나면 다시 뜬다', () => {
  const v = String(now + WEEK);
  assert.equal(shouldShow([v, v], now + 6 * day), false);
  assert.equal(shouldShow([v, v], now + 7 * day), true);
});

test('저장소 하나만 남아 있어도 지킨다(localStorage 가 막혔거나 쿠키가 지워진 경우)', () => {
  const v = String(now + WEEK);
  assert.equal(shouldShow([null, v], now + day), false);
  assert.equal(shouldShow([v, null], now + day), false);
});

test('들어가기를 누른 사람에게는 다시 안 뜬다', () => {
  assert.equal(shouldShow(['joined', null], now + 400 * day), false);
  assert.equal(shouldShow([null, 'joined'], now), false);
});

test('망가진 값이나 7일보다 먼 값은 무시한다', () => {
  assert.equal(shouldShow(['abc', ''], now), true);
  assert.equal(shouldShow([String(now + 30 * day), null], now), true);
});

test('끝내는 날을 정하면 그날 0시(한국 시각)부터 안 뜬다', () => {
  assert.equal(shouldShow([null, null], Date.UTC(2026, 11, 30, 14, 59), '2026-12-31'), true);
  assert.equal(shouldShow([null, null], Date.UTC(2026, 11, 30, 15, 0), '2026-12-31'), false);
});

test('지문 페이지 스크립트(assets/openchat.js)도 첫 화면과 같은 규칙으로 판단한다', async () => {
  const fs = await import('node:fs');
  const vm = await import('node:vm');
  const ctx = { window: {}, document: { body: null } };  // body 가 없으면 판단 함수만 내놓고 그리지 않는다
  vm.runInNewContext(fs.readFileSync(new URL('../assets/openchat.js', import.meta.url), 'utf8'), ctx);
  const page = ctx.window.dkhOpenChat;
  assert.equal(page.WEEK, WEEK);
  const v = String(now + WEEK);
  const cases = [[null, null], ['joined', null], [null, 'joined'], [v, null], [null, v], ['garbage', null], [String(now + 30 * day), null], [String(now - day), null]];
  for (const s of cases) {
    for (const t of [now, now + 6 * day, now + 8 * day]) {
      assert.equal(page.shouldShow(s, t, ''), shouldShow(s, t, ''), JSON.stringify([s, t]));
    }
  }
  assert.equal(page.shouldShow([null], now, '2026-12-03'), shouldShow([null], now, '2026-12-03'));
});
