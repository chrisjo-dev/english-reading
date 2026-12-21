// docs/API.md 가 worker 코드와 어긋나지 않는지 본다(경로, mascot 링크, cron). 문장 내용은 보지 않는다.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (p) => readFileSync(p, 'utf8');
const doc = read('docs/API.md');

test('worker/index.js 의 모든 경로가 docs/API.md 에 있다', () => {
  const paths = [...read('worker/index.js').matchAll(/pathname === '([^']+)'/g)].map((m) => m[1]);
  assert.ok(paths.length >= 6, `경로를 ${paths.length}개만 뽑음`);
  for (const p of paths) assert.ok(doc.includes(p), `docs/API.md 에 ${p} 가 없음`);
});

test('docs/API.md 에 MASCOT_API.md 링크가 있다', () => {
  assert.ok(doc.includes('MASCOT_API.md'));
});

test('wrangler.jsonc 의 cron 이 docs/API.md 에 그대로 있다', () => {
  const m = read('worker/wrangler.jsonc').match(/"crons"\s*:\s*\[([^\]]*)\]/);
  assert.ok(m, 'crons 를 못 찾음');
  const crons = [...m[1].matchAll(/"([^"]+)"/g)].map((x) => x[1]);
  assert.equal(crons.length, 2);
  for (const c of crons) assert.ok(doc.includes(c), `docs/API.md 에 cron ${c} 가 없음`);
});
