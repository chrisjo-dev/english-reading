// docs/TESTING.md 가 ci.yml, tools/test.sh 와 어긋나면 실패한다.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const doc = read('docs/TESTING.md');
const ci = read('.github/workflows/ci.yml');
const script = read('tools/test.sh');

test('ci.yml 의 python/node 버전이 문서에 있다', () => {
  const py = ci.match(/python-version:\s*"?([\d.]+)"?/);
  const node = ci.match(/node-version:\s*"?([\d.]+)"?/);
  assert.ok(py && node, 'ci.yml 에서 버전을 못 찾음');
  assert.ok(doc.includes(py[1]), `문서에 python ${py[1]} 없음`);
  assert.ok(doc.includes(node[1]), `문서에 node ${node[1]} 없음`);
});

test('tools/test.sh 의 명령 조각이 스크립트와 문서에 모두 있다', () => {
  const cmds = script
    .split('\n')
    .filter((l) => l.trim() && !/^\s*#/.test(l) && !/^\s*(set|cd)\b/.test(l))
    .join('\n');
  for (const frag of ['python -m pytest -q tests', 'tests/*.test.mjs', 'worker/*.test.mjs', 'tools/cf/*.test.mjs']) {
    assert.ok(cmds.includes(frag), `tools/test.sh 에 ${frag} 없음`);
    assert.ok(doc.includes(frag), `문서에 ${frag} 없음`);
  }
});

test('문서에 훅과 지문 검사 안내가 있다', () => {
  for (const s of ['core.hooksPath .githooks', '--no-verify', 'check_content.py --all', 'check_content.py --pool']) {
    assert.ok(doc.includes(s), `문서에 ${s} 없음`);
  }
});
